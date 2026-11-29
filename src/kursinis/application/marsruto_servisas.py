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

    CANDIDATES = 3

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
        seed: int | None = None,
        avoid_sequence: Sequence[str] | None = None,
    ) -> Route:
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
        if addresses <= 10:
            return 24
        if addresses <= 25:
            return 16
        if addresses <= 60:
            return 12
        if addresses <= 150:
            return 8
        return 4

    def manual_route(
        self,
        orders: Sequence[Order],
        matrix: DistanceMatrix,
        sequence: Sequence[str],
        initial_sequence: Sequence[str] | None = None,
        client_id: str | None = None,
    ) -> Route:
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
        validated = self._validate_orders(orders)
        return validate_initial_route(tuple(sequence), self.delivery_addresses(validated))

    def delivery_addresses(self, orders: Sequence[Order]) -> list[str]:
        return list(dict.fromkeys(order.address for order in orders))

    def move(
        self,
        sequence: Sequence[str],
        index: int,
        delta: int,
    ) -> tuple[str, ...]:
        return move_stop(sequence, index, delta)

    def route_minutes(
        self,
        orders: Sequence[Order],
        matrix: DistanceMatrix,
        sequence: Sequence[str],
    ) -> int:
        validated = self._validate_orders(orders)
        deliveries = Counter(order.address for order in validated)
        return route_minutes(sequence, matrix, self._unload_minutes, deliveries)

    def breakdown(
        self,
        orders: Sequence[Order],
        matrix: DistanceMatrix,
        sequence: Sequence[str],
    ) -> list[RouteStep]:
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
        validated = self._validate_orders(orders)
        addresses = self.delivery_addresses(validated)
        for address in addresses:
            if not matrix.has(address):
                raise UnknownAddressError(address)
        return addresses, Counter(order.address for order in validated)

    def _assert_client_scope(self, client_id: str, orders: Sequence[Order]) -> None:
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
