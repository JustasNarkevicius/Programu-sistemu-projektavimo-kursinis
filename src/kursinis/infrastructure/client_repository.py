"""Kliento (tenant) duomenų repozitorija.

Visi su klientu susiję duomenys turi aiškią priklausomybę klientui.
Atskyrimą užtikrina logika: repozitorija veikia vieno kliento kontekste ir
atmeta bet kokį įrašą, kurio ``client_id`` nesutampa su kontekstu.
Failų vietą laikyti apsauga nepakanka.
"""

from __future__ import annotations

from pathlib import Path

from ..domain.errors import ClientDataError, CrossClientAccessError
from ..domain.models import DistanceMatrix, Order
from .csv_repository import (
    ORDERS_FILE,
    TRAVEL_TIMES_FILE,
    read_distance_matrix,
    read_orders,
)


class ClientScopedRepository:
    """Prieiga prie vieno kliento užsakymų ir kelionės laikų matricos."""

    def __init__(self, client_id: str, data_root: Path | str = "data") -> None:
        self._client_id = client_id
        self._data_root = Path(data_root)
        self._client_dir = self._data_root / client_id
        if not self._client_dir.is_dir():
            raise ClientDataError(
                f"Kliento '{client_id}' duomenų katalogas nerastas: {self._client_dir}"
            )

    @property
    def client_id(self) -> str:
        return self._client_id

    def load_orders(self) -> list[Order]:
        """Grąžina tik šio kliento užsakymus."""
        orders = read_orders(self._client_dir / ORDERS_FILE)
        return [self._assert_owned(order) for order in orders]

    def load_matrix(self) -> DistanceMatrix:
        return read_distance_matrix(self._client_dir / TRAVEL_TIMES_FILE)

    def _assert_owned(self, order: Order) -> Order:
        if order.client_id != self._client_id:
            raise CrossClientAccessError(order.client_id, self._client_id)
        return order
