from __future__ import annotations

import re
from pathlib import Path

from ..domain.errors import ClientDataError, CrossClientAccessError
from ..domain.models import DistanceMatrix, Order
from .csv_duomenys import (
    ORDERS_FILE,
    TRAVEL_TIMES_FILE,
    read_distance_matrix,
    read_orders,
)

CLIENT_ID_PATTERN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]*$")


class ClientScopedRepository:

    def __init__(self, client_id: str, data_root: Path | str = "data") -> None:
        if not CLIENT_ID_PATTERN.match(client_id or ""):
            raise ClientDataError(
                f"Netinkamas kliento identifikatorius '{client_id}': leidžiamos "
                "tik raidės, skaitmenys, '_' ir '-'."
            )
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

    @property
    def orders_path(self) -> Path:
        return self._client_dir / ORDERS_FILE

    @property
    def matrix_path(self) -> Path:
        return self._data_root / TRAVEL_TIMES_FILE

    def load_orders(self) -> list[Order]:
        orders = read_orders(self.orders_path)
        return [self._assert_owned(order) for order in orders]

    def load_matrix(self) -> DistanceMatrix:
        return read_distance_matrix(self.matrix_path)

    def _assert_owned(self, order: Order) -> Order:
        if order.client_id != self._client_id:
            raise CrossClientAccessError(order.client_id, self._client_id)
        return order
