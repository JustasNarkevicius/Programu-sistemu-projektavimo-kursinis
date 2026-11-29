"""Kliento (tenant) duomenų repozitorija.

Duomenų išdėstymas::

    data/
    ├── travel_times.csv        # VIENA bendra kelionės laikų matrica
    └── client_x/
        └── orders.csv          # tik to kliento užsakymai

Matrica yra bendra visiems klientams (tai fizinė kelių tinklo savybė, ne
kliento duomenys). Klientui priklauso tik užsakymai. Atskyrimą užtikrina
logika: repozitorija veikia vieno kliento kontekste ir atmeta bet kokį
užsakymo įrašą, kurio ``client_id`` nesutampa su kontekstu. Failų vieta
laikyti apsauga nepakanka – net jei bendroje matricoje yra kito kliento
adresų, svetimas užsakymas vis tiek nebus apdorotas.
"""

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

#: Leidžiama kliento identifikatoriaus forma. Tikrinama todėl, kad kliento
#: identifikatorius tampa katalogo vardu: be patikros ``--client ../..``
#: išeitų iš duomenų katalogo, t. y. izoliaciją būtų galima apeiti per įvestį.
CLIENT_ID_PATTERN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]*$")


class ClientScopedRepository:
    """Prieiga prie vieno kliento užsakymų ir bendros kelionės laikų matricos."""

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
        """Bendra matrica – viena visiems klientams."""
        return self._data_root / TRAVEL_TIMES_FILE

    def load_orders(self) -> list[Order]:
        """Grąžina tik šio kliento užsakymus."""
        orders = read_orders(self.orders_path)
        return [self._assert_owned(order) for order in orders]

    def load_matrix(self) -> DistanceMatrix:
        """Grąžina bendrą kelionės laikų matricą."""
        return read_distance_matrix(self.matrix_path)

    def _assert_owned(self, order: Order) -> Order:
        if order.client_id != self._client_id:
            raise CrossClientAccessError(order.client_id, self._client_id)
        return order
