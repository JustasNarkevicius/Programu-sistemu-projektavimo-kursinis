"""Naudojimo atvejų fasadas, kurį kviečia API.

Čia yra vienintelė vieta, kur kliento konfigūracija (`unload_minutes`)
paverčiama `RoutingService` parametru, o sugeneruotas maršrutas įrašomas į
duomenų saugyklą. API sluoksnyje verslo logikos nėra.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from ..domain.errors import RouteNotFoundError
from ..domain.models import (
    WAREHOUSE_KEY,
    ClientSettings,
    DistanceMatrix,
    Order,
    RouteRecord,
    RouteStep,
)
from ..infrastructure.sqlite_repozitorija import SqliteClientStore
from ..infrastructure.uzsakymu_biblioteka import OrderLibrary
from .marsruto_servisas import RoutingService
from .uzsakymu_generatorius import OrderGenerator

HISTORY_LIMIT = 20


@dataclass(frozen=True)
class RouteResult:

    record: RouteRecord
    steps: list[RouteStep]


@dataclass(frozen=True)
class RouteEvaluation:
    """Maršruto įvertinimas neįrašant į istoriją (sąsajos peržiūrai)."""

    sequence: tuple[str, ...]
    total_minutes: int
    steps: list[RouteStep]


class PlanavimoServisas:
    def __init__(
        self,
        store: SqliteClientStore,
        matrix: DistanceMatrix,
        *,
        created_by: str,
        library: OrderLibrary | None = None,
    ) -> None:
        self._store = store
        self._matrix = matrix
        self._created_by = created_by
        self._library = library or OrderLibrary()
        self._service = RoutingService(unload_minutes=store.settings().unload_minutes)

    @property
    def client_id(self) -> str:
        return self._store.client_id

    @property
    def matrix(self) -> DistanceMatrix:
        return self._matrix

    def settings(self) -> ClientSettings:
        return self._store.settings()

    def update_settings(
        self,
        *,
        unload_minutes: int | None = None,
        default_order_count: int | None = None,
    ) -> ClientSettings:
        settings = self._store.update_settings(
            unload_minutes=unload_minutes,
            default_order_count=default_order_count,
        )
        self._service = RoutingService(unload_minutes=settings.unload_minutes)
        return settings

    def orders(self) -> list[Order]:
        return self._store.list_orders()

    def generate_orders(
        self,
        count: int | None = None,
        seed: int | None = None,
    ) -> list[Order]:
        settings = self._store.settings()
        generator = OrderGenerator(self._library)
        generated = generator.generate(
            self.client_id,
            settings.default_order_count if count is None else count,
            seed=seed,
        )
        return self._store.replace_orders(generated.orders)

    def set_orders(self, orders: Sequence[Order]) -> list[Order]:
        return self._store.replace_orders(orders)

    def evaluate(self, sequence: Sequence[str]) -> RouteEvaluation:
        orders = self._store.list_orders()
        validated = self._service.validate_route(orders, _full_route(sequence))
        return RouteEvaluation(
            sequence=validated,
            total_minutes=self._service.route_minutes(orders, self._matrix, validated),
            steps=self._service.breakdown(orders, self._matrix, validated),
        )

    def optimize(
        self,
        *,
        initial_sequence: Sequence[str] | None = None,
        seed: int | None = None,
        avoid_sequence: Sequence[str] | None = None,
    ) -> RouteResult:
        initial = None if initial_sequence is None else _full_route(initial_sequence)
        avoid = None if avoid_sequence is None else _full_route(avoid_sequence)

        orders = self._store.list_orders()
        route = self._service.optimize(
            self.client_id,
            orders,
            self._matrix,
            initial_sequence=initial,
            seed=seed,
            avoid_sequence=avoid,
        )
        record = self._store.add_route(
            sequence=route.sequence,
            initial_sequence=tuple(initial or ()),
            total_minutes=route.total_minutes,
            improved=route.improved,
            created_by=self._created_by,
            seed=seed,
        )
        return RouteResult(
            record=record,
            steps=self._service.breakdown(orders, self._matrix, route.sequence),
        )

    def edit(self, route_id: int, sequence: Sequence[str]) -> RouteResult:
        record = self._store.get_route(route_id)
        if record is None:
            raise RouteNotFoundError(route_id)

        orders = self._store.list_orders()
        route = self._service.manual_route(
            orders,
            self._matrix,
            _full_route(sequence),
            initial_sequence=record.initial_sequence or None,
            client_id=self.client_id,
        )
        updated = self._store.update_route(
            route_id,
            sequence=route.sequence,
            total_minutes=route.total_minutes,
            improved=route.improved,
            created_by=self._created_by,
        )
        if updated is None:
            raise RouteNotFoundError(route_id)

        return RouteResult(
            record=updated,
            steps=self._service.breakdown(orders, self._matrix, route.sequence),
        )

    def history(self, limit: int = HISTORY_LIMIT) -> list[RouteRecord]:
        return self._store.list_routes(limit)

    def view(self, route_id: int) -> RouteResult:
        record = self._store.get_route(route_id)
        if record is None:
            raise RouteNotFoundError(route_id)

        return RouteResult(
            record=record,
            steps=self._service.breakdown(
                self._store.list_orders(),
                self._matrix,
                record.sequence,
            ),
        )


def _full_route(sequence: Sequence[str]) -> tuple[str, ...]:
    """Priima ir `A, B, C`, ir `S, A, B, C, S` formą, grąžina pilną seką."""

    stops = [stop for stop in sequence if stop]
    if stops and stops[0] == WAREHOUSE_KEY:
        stops = stops[1:]
    if stops and stops[-1] == WAREHOUSE_KEY:
        stops = stops[:-1]
    return (WAREHOUSE_KEY, *stops, WAREHOUSE_KEY)


__all__ = ["PlanavimoServisas", "RouteEvaluation", "RouteResult"]
