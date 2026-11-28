"""CSV duomenų nuskaitymas.

Formatai:
* ``data/travel_times.csv``       – ``from,to,minutes`` (bendra, simetriška
  matrica visiems klientams)
* ``data/<client>/orders.csv``    – ``order_id,address,client_id``
* ``data/orders_library.csv``     – ``order_id,address`` (bendra neužpildytų
  užsakymų biblioteka, klientas priskiriamas generavimo metu)
"""

from __future__ import annotations

import csv
from pathlib import Path

from ..domain.errors import ClientDataError
from ..domain.models import DistanceMatrix, LibraryOrder, Order

ORDERS_FILE = "orders.csv"
ORDERS_LIBRARY_FILE = "orders_library.csv"
TRAVEL_TIMES_FILE = "travel_times.csv"


def read_orders(path: Path) -> list[Order]:
    """Nuskaito užsakymų failą įvedimo tvarka."""
    if not path.is_file():
        raise ClientDataError(f"Užsakymų failas nerastas: {path}")

    orders: list[Order] = []
    with path.open(encoding="utf-8", newline="") as handle:
        for line_number, row in enumerate(csv.DictReader(handle), start=2):
            try:
                orders.append(
                    Order(
                        order_id=row["order_id"].strip(),
                        address=row["address"].strip(),
                        client_id=row["client_id"].strip(),
                    )
                )
            except (KeyError, AttributeError, TypeError) as exc:
                raise ClientDataError(
                    f"{path.name}:{line_number}: laukiama struktūra "
                    "'order_id,address,client_id'."
                ) from exc

    return orders


def read_orders_library(path: Path) -> list[LibraryOrder]:
    """Nuskaito bendrą užsakymų biblioteką (be kliento priskyrimo)."""
    if not path.is_file():
        raise ClientDataError(f"Užsakymų bibliotekos failas nerastas: {path}")

    orders: list[LibraryOrder] = []
    with path.open(encoding="utf-8", newline="") as handle:
        for line_number, row in enumerate(csv.DictReader(handle), start=2):
            try:
                orders.append(
                    LibraryOrder(
                        order_id=row["order_id"].strip(),
                        address=row["address"].strip(),
                    )
                )
            except (KeyError, AttributeError, TypeError) as exc:
                raise ClientDataError(
                    f"{path.name}:{line_number}: laukiama struktūra "
                    "'order_id,address'."
                ) from exc

    return orders


def read_distance_matrix(path: Path) -> DistanceMatrix:
    """Nuskaito kelionės laikų matricą ir užpildo abi kryptis."""
    if not path.is_file():
        raise ClientDataError(f"Kelionės laikų failas nerastas: {path}")

    matrix = DistanceMatrix()
    with path.open(encoding="utf-8", newline="") as handle:
        for line_number, row in enumerate(csv.DictReader(handle), start=2):
            try:
                matrix.add(
                    source=row["from"].strip(),
                    target=row["to"].strip(),
                    minutes=int(row["minutes"]),
                )
            except (KeyError, AttributeError, TypeError, ValueError) as exc:
                raise ClientDataError(
                    f"{path.name}:{line_number}: laukiama struktūra "
                    "'from,to,minutes' su sveiku minučių skaičiumi."
                ) from exc

    return matrix
