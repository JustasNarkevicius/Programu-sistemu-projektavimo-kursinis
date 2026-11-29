"""Maršruto generavimo paslauga – verslo taisyklės.

Sluoksnis jungia domeną su duomenų šaltiniais ir priima sprendimus,
kurių negali priimti nei grynas algoritmas, nei CSV nuskaitymas.

Maršrutas generuojamas **atsitiktinai, bet laikantis taisyklių**:
paleidžiami keli randomizuoto artimiausio kaimyno variantai, kiekvienas
pagerinamas 2-opt, o rezultatas lyginamas su pradine seka. Perdavus
``seed`` rezultatas atkuriamas, todėl demonstracija ir testai lieka
pakartojami.
"""

from __future__ import annotations

import random
from collections import Counter
from collections.abc import Sequence

from ..domain.errors import (
    CrossClientAccessError,
    EmptyOrderListError,
    MissingAddressError,
    UnknownAddressError,
)
from ..domain.models import DistanceMatrix, Order, Route, RouteStep
from ..domain.optimizer import (
    WAREHOUSE_KEY,
    initial_route,
    move_stop,
    nearest_neighbor_route,
    random_initial_route,
    randomized_nearest_neighbor_route,
    route_breakdown,
    route_minutes,
    select_best_route,
    two_opt,
    validate_initial_route,
)


class RoutingService:
    """Generuoja optimaliausią pristatymo maršrutą vienam klientui."""

    #: Kiek artimiausių kandidatų renkasi randomizuotas kaimynas.
    CANDIDATES = 3

    def __init__(self, unload_minutes: int = 5) -> None:
        if unload_minutes < 0:
            raise ValueError("Iškrovimo trukmė negali būti neigiama.")
        self._unload_minutes = unload_minutes

    @property
    def unload_minutes(self) -> int:
        return self._unload_minutes

    # --- Generavimas -----------------------------------------------------

    def optimize(
        self,
        client_id: str,
        orders: Sequence[Order],
        matrix: DistanceMatrix,
        initial_sequence: Sequence[str] | None = None,
        seed: int | None = None,
        avoid_sequence: Sequence[str] | None = None,
    ) -> Route:
        """Grąžina maršrutą pagal I etapo verslo taisykles.

        1. Maršrutas prasideda ir pasibaigia sandėlyje.
        2. Rezultatas neturi būti ilgesnis už pradinį maršrutą.
        3. Kiekvienas pristatymo adresas aplankomas tik vieną kartą.
        4. Vienodi adresai apdorojami kaip esantys greta, o iškrovimas
           skaičiuojamas už kiekvieną tame adrese esantį užsakymą.

        ``seed`` atkartoja atsitiktinį generavimą, o ``avoid_sequence``
        leidžia prašyti *kito* maršruto nei ankstesnis (sąsajos mygtukas
        „Generuoti iš naujo“).
        """
        self._assert_client_scope(client_id, orders)
        addresses, deliveries_per_address = self._prepare_orders(orders, matrix)

        rng = random.Random(seed)

        if initial_sequence is None:
            initial = random_initial_route(addresses, rng)
        else:
            initial = validate_initial_route(tuple(initial_sequence), addresses)

        candidates = self.candidates(addresses, matrix, rng)

        return self.select(
            initial=initial,
            candidates=candidates,
            matrix=matrix,
            deliveries_per_address=deliveries_per_address,
            avoid_sequence=avoid_sequence,
        )

    def candidates(
        self,
        addresses: Sequence[str],
        matrix: DistanceMatrix,
        rng: random.Random | None = None,
    ) -> list[tuple[str, ...]]:
        """Kandidatai: deterministinis NN + keli randomizuoti 2-opt variantai."""
        generator = rng or random.Random()
        found: list[tuple[str, ...]] = [nearest_neighbor_route(addresses, matrix)]

        for _ in range(self.restarts_for(len(addresses))):
            randomized = randomized_nearest_neighbor_route(
                addresses, matrix, generator, self.CANDIDATES
            )
            found.append(two_opt(randomized, matrix))

        return list(dict.fromkeys(found))

    def select(
        self,
        initial: tuple[str, ...],
        candidates: Sequence[tuple[str, ...]],
        matrix: DistanceMatrix,
        deliveries_per_address: dict[str, int] | None = None,
        avoid_sequence: Sequence[str] | None = None,
    ) -> Route:
        """Pasirenka geriausią kandidatą per domeno sprendimą.

        Pati 2-oji verslo taisyklė realizuota vienoje vietoje –
        :func:`~kursinis.domain.optimizer.select_best_route`; servisas tik
        perduoda savo iškrovimo trukmę, kad taisyklė nebūtų dubliuojama.
        """
        return select_best_route(
            initial=initial,
            candidates=candidates,
            matrix=matrix,
            unload_minutes=self._unload_minutes,
            deliveries_per_address=deliveries_per_address,
            avoid_sequence=avoid_sequence,
        )

    @staticmethod
    def restarts_for(addresses: int) -> int:
        """Paleidimų skaičius priklauso nuo maršruto dydžio (našumo kriterijus)."""
        if addresses <= 10:
            return 24
        if addresses <= 25:
            return 16
        if addresses <= 60:
            return 12
        if addresses <= 150:
            return 8
        return 4

    # --- Rankinis redagavimas -------------------------------------------

    def manual_route(
        self,
        orders: Sequence[Order],
        matrix: DistanceMatrix,
        sequence: Sequence[str],
        initial_sequence: Sequence[str] | None = None,
        client_id: str | None = None,
    ) -> Route:
        """Įvertina rankiniu būdu sudėtą maršrutą.

        Rankiniam redagavimui prastesnis rezultatas negrąžinamas atgal –
        jis priimamas, bet pažymimas ``improved=False``, kad sąsaja galėtų
        įspėti. Automatinė optimizacija tokiu atveju visada grąžintų
        pradinę seką.
        """
        if client_id is not None:
            self._assert_client_scope(client_id, orders)

        addresses, deliveries = self._prepare_orders(orders, matrix)

        chosen = validate_initial_route(tuple(sequence), addresses)
        baseline = initial_route(addresses)
        if initial_sequence is not None:
            baseline = validate_initial_route(tuple(initial_sequence), addresses)

        chosen_minutes = route_minutes(chosen, matrix, self._unload_minutes, deliveries)
        baseline_minutes = route_minutes(
            baseline, matrix, self._unload_minutes, deliveries
        )

        return Route(
            sequence=chosen,
            total_minutes=chosen_minutes,
            improved=chosen_minutes < baseline_minutes,
        )

    def validate_route(
        self,
        orders: Sequence[Order],
        sequence: Sequence[str],
    ) -> tuple[str, ...]:
        """Tikrina, ar seka yra tų pačių adresų ``S ... S`` permutacija."""
        validated = self._validate_orders(orders)
        return validate_initial_route(tuple(sequence), self.delivery_addresses(validated))

    def delivery_addresses(self, orders: Sequence[Order]) -> list[str]:
        """Unikalūs pristatymo adresai įvedimo tvarka (vienodi adresai – vienas)."""
        return list(dict.fromkeys(order.address for order in orders))

    def move(
        self,
        sequence: Sequence[str],
        index: int,
        delta: int,
    ) -> tuple[str, ...]:
        """Rankinio redagavimo pagalbinė funkcija (žr. :func:`move_stop`)."""
        return move_stop(sequence, index, delta)

    # --- Pagalbinės ------------------------------------------------------

    def route_minutes(
        self,
        orders: Sequence[Order],
        matrix: DistanceMatrix,
        sequence: Sequence[str],
    ) -> int:
        """Bendra nurodytos sekos trukmė (naudojama demonstravimui ir testams)."""
        validated = self._validate_orders(orders)
        deliveries = Counter(order.address for order in validated)
        return route_minutes(sequence, matrix, self._unload_minutes, deliveries)

    def breakdown(
        self,
        orders: Sequence[Order],
        matrix: DistanceMatrix,
        sequence: Sequence[str],
    ) -> list[RouteStep]:
        """Sekos suskaidymas: kelionė, iškrovimas ir kaupiamasis laikas.

        Naudojama sąsajoje ir CLI, kad būtų matoma, iš ko susideda bendra
        trukmė (įskaitant iškrovimą už kiekvieną vienodo adreso užsakymą).
        """
        validated = self._validate_orders(orders)
        deliveries = Counter(order.address for order in validated)
        return route_breakdown(
            sequence, matrix, self._unload_minutes, deliveries
        )

    def _prepare_orders(
        self,
        orders: Sequence[Order],
        matrix: DistanceMatrix,
    ) -> tuple[list[str], Counter[str]]:
        """Validuoja užsakymus ir grąžina adresus bei iškrovimų skaičių jiems.

        Bendra ``optimize`` ir ``manual_route`` įžanga – kad adresų bei
        matricos patikra nebūtų dubliuojama.
        """
        validated = self._validate_orders(orders)
        addresses = self.delivery_addresses(validated)
        for address in addresses:
            if not matrix.has(address):
                raise UnknownAddressError(address)
        return addresses, Counter(order.address for order in validated)

    def _assert_client_scope(self, client_id: str, orders: Sequence[Order]) -> None:
        """Kito kliento duomenys atmetami logikos lygiu, o ne sąsajoje."""
        for order in orders:
            if order.client_id != client_id:
                raise CrossClientAccessError(order.client_id, client_id)

    def _validate_orders(self, orders: Sequence[Order]) -> list[Order]:
        if not orders:
            raise EmptyOrderListError()

        validated: list[Order] = []
        for order in orders:
            if not order.address or not order.address.strip():
                raise MissingAddressError(order.order_id)
            validated.append(order)
        return validated


__all__ = ["RoutingService", "WAREHOUSE_KEY"]
