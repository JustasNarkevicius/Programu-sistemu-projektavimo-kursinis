from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum

from .errors import UnknownAddressError

WAREHOUSE_KEY = "S"


class Role(StrEnum):
    """Naudotojo rolė. Teises tikrina serveris, o ne sąsaja."""

    DISPATCHER = "dispatcher"
    COURIER = "courier"

    @property
    def can_write(self) -> bool:
        return self is Role.DISPATCHER


@dataclass(frozen=True)
class ClientSettings:

    client_id: str
    unload_minutes: int
    default_order_count: int


@dataclass(frozen=True)
class RouteRecord:

    route_id: int
    client_id: str
    sequence: tuple[str, ...]
    total_minutes: int
    improved: bool
    created_by: str
    created_at: str
    seed: int | None = None
    initial_sequence: tuple[str, ...] = ()


@dataclass(frozen=True)
class Order:

    order_id: str
    address: str
    client_id: str


@dataclass(frozen=True)
class LibraryOrder:

    order_id: str
    address: str


@dataclass(frozen=True)
class Route:

    sequence: tuple[str, ...]
    total_minutes: int
    improved: bool

    def __str__(self) -> str:
        return " -> ".join(self.sequence)


@dataclass(frozen=True)
class RouteStep:

    index: int
    address: str
    travel_minutes: int
    unload_minutes: int
    total_minutes: int

    @property
    def is_warehouse(self) -> bool:
        return self.address == WAREHOUSE_KEY


@dataclass(frozen=True)
class DistanceMatrix:

    _times: dict[tuple[str, str], int] = field(default_factory=dict)
    _points: set[str] = field(default_factory=set)

    def __post_init__(self) -> None:
        if self._times:
            self._points.update(point for pair in self._times for point in pair)
        if self._points and WAREHOUSE_KEY not in self._points:
            raise ValueError(
                f"Matricoje turi būti sandėlio raktas '{WAREHOUSE_KEY}'."
            )

    def add(self, source: str, target: str, minutes: int) -> None:
        if minutes < 0:
            raise ValueError(
                f"Kelionės laikas negali būti neigiamas ({source} -> {target})."
            )
        self._times[(source, target)] = minutes
        self._times[(target, source)] = minutes
        self._points.add(source)
        self._points.add(target)

    def minutes(self, source: str, target: str) -> int:
        if source == target:
            if not self.has(source):
                raise UnknownAddressError(source)
            return 0
        try:
            return self._times[(source, target)]
        except KeyError:
            unknown = target if self.has(source) else source
            raise UnknownAddressError(unknown) from None

    def known_addresses(self) -> set[str]:
        return set(self._points) or {WAREHOUSE_KEY}

    def has(self, address: str) -> bool:
        return address in self._points

    def delivery_addresses(self) -> set[str]:
        return self.known_addresses() - {WAREHOUSE_KEY}
