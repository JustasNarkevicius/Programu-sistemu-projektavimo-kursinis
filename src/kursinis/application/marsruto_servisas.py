"""Maršruto generavimo paslauga – verslo taisyklės.

Sluoksnis jungia domeną su duomenų šaltiniais ir priima sprendimus,
kurių negali priimti nei grynas algoritmas, nei CSV nuskaitymas.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Sequence

from ..domain.errors import (
    CrossClientAccessError,
    EmptyOrderListError,
    MissingAddressError,
    UnknownAddressError,
)
from ..domain.models import DistanceMatrix, Order, Route
from ..domain.optimizer import (
    initial_route,
    nearest_neighbor_route,
    route_minutes,
    select_route,
    validate_initial_route,
)


class RoutingService:
    """Generuoja optimaliausią pristatymo maršrutą vienam klientui."""

    def __init__(self, unload_minutes: int = 5) -> None:
        if unload_minutes < 0:
            raise ValueError("Iškrovimo trukmė negali būti neigiama.")
        self._unload_minutes = unload_minutes

    @property
    def unload_minutes(self) -> int:
        return self._unload_minutes

    def optimize(
        self,
        client_id: str,
        orders: Sequence[Order],
        matrix: DistanceMatrix,
        initial_sequence: Sequence[str] | None = None,
    ) -> Route:
        """Grąžina maršrutą pagal I etapo verslo taisykles.

        1. Maršrutas prasideda ir pasibaigia sandėlyje.
        2. Rezultatas neturi būti ilgesnis už pradinį maršrutą.
        3. Kiekvienas pristatymo adresas aplankomas tik vieną kartą.
        4. Vienodi adresai apdorojami kaip esantys greta, o iškrovimas
           skaičiuojamas už kiekvieną tame adrese esantį užsakymą.
        """
        self._assert_client_scope(client_id, orders)
        validated = self._validate_orders(orders)

        # Unikalūs adresai įvedimo tvarka: tai užtikrina, kad vienodi
        # adresai liktų greta pradiniame maršrute.
        addresses: list[str] = list(dict.fromkeys(order.address for order in validated))
        deliveries_per_address = Counter(order.address for order in validated)

        for address in addresses:
            if not matrix.has(address):
                raise UnknownAddressError(address)

        if initial_sequence is None:
            initial = initial_route(addresses)
        else:
            initial = validate_initial_route(tuple(initial_sequence), addresses)

        optimized = nearest_neighbor_route(addresses, matrix)

        return select_route(
            initial=initial,
            optimized=optimized,
            matrix=matrix,
            unload_minutes=self._unload_minutes,
            deliveries_per_address=deliveries_per_address,
        )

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
