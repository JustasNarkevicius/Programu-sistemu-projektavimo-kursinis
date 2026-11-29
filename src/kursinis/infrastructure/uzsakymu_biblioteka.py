"""Bendros užsakymų bibliotekos repozitorija.

Biblioteka laikoma viename bendrame faile::

    data/
    ├── travel_times.csv      # VIENA bendra kelionės laikų matrica
    ├── orders_library.csv    # VIENA bendra neužpildytų užsakymų biblioteka
    └── client_x/
        └── orders.csv        # kliento pavyzdiniai užsakymai

Biblioteka klientų nepažįsta: joje yra tik užsakymo numeris ir adresas.
Todėl generuodama užsakymus repozitorija nesuteikia prieigos prie svetimų
duomenų – klientą priskiria :class:`~kursinis.application.uzsakymu_generatorius.OrderGenerator`.
Kiekvienas generavimas ima **kitą atsitiktinę imtį be pakartojimų**, todėl
sąsajoje generavimą galima kviesti kiek nori kartų.
"""

from __future__ import annotations

import random
from pathlib import Path

from ..domain.errors import OrderGenerationError
from ..domain.models import LibraryOrder
from .csv_duomenys import ORDERS_LIBRARY_FILE, read_orders_library


class OrderLibrary:
    """Prieiga prie bendros užsakymų bibliotekos ir atsitiktinė imtis."""

    def __init__(self, data_root: Path | str = "data") -> None:
        self._data_root = Path(data_root)
        self._path = self._data_root / ORDERS_LIBRARY_FILE
        self._orders: list[LibraryOrder] | None = None

    @property
    def path(self) -> Path:
        return self._path

    def load(self) -> list[LibraryOrder]:
        """Visi bibliotekos užsakymai (nuskaitomi vieną kartą)."""
        if self._orders is None:
            if not self._path.is_file():
                raise OrderGenerationError(
                    f"užsakymų bibliotekos failas nerastas: {self._path}"
                )
            self._orders = read_orders_library(self._path)
        return self._orders

    @property
    def size(self) -> int:
        """Kiek užsakymų iš viso yra bibliotekoje."""
        return len(self.load())

    def addresses(self) -> set[str]:
        """Visi bibliotekoje pasitaikantys adresai."""
        return {order.address for order in self.load()}

    def sample(
        self,
        count: int,
        rng: random.Random | None = None,
    ) -> list[LibraryOrder]:
        """Atsitiktinė ``count`` užsakymų imtis **be pakartojimų**."""
        if count < 1:
            raise OrderGenerationError("užsakymų skaičius turi būti bent 1.")
        if count > self.size:
            raise OrderGenerationError(
                f"prašoma {count} užsakymų, o bibliotekoje jų tik {self.size}."
            )
        return (rng or random).sample(self.load(), count)
