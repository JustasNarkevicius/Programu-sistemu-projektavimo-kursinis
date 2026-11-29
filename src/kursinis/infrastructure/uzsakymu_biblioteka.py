from __future__ import annotations

import random
from pathlib import Path

from ..domain.errors import OrderGenerationError
from ..domain.models import LibraryOrder
from .csv_duomenys import ORDERS_LIBRARY_FILE, read_orders_library


class OrderLibrary:

    def __init__(self, data_root: Path | str = "data") -> None:
        self._data_root = Path(data_root)
        self._path = self._data_root / ORDERS_LIBRARY_FILE
        self._orders: list[LibraryOrder] | None = None

    @property
    def path(self) -> Path:
        return self._path

    def load(self) -> list[LibraryOrder]:
        if self._orders is None:
            if not self._path.is_file():
                raise OrderGenerationError(
                    f"užsakymų bibliotekos failas nerastas: {self._path}"
                )
            self._orders = read_orders_library(self._path)
        return self._orders

    @property
    def size(self) -> int:
        return len(self.load())

    def addresses(self) -> set[str]:
        return {order.address for order in self.load()}

    def sample(
        self,
        count: int,
        rng: random.Random | None = None,
    ) -> list[LibraryOrder]:
        if count < 1:
            raise OrderGenerationError("užsakymų skaičius turi būti bent 1.")
        if count > self.size:
            raise OrderGenerationError(
                f"prašoma {count} užsakymų, o bibliotekoje jų tik {self.size}."
            )
        return (rng or random).sample(self.load(), count)
