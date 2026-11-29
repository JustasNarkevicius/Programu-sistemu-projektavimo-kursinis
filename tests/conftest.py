from __future__ import annotations

import pytest

from kursinis.domain.models import DistanceMatrix, Order

ETALONAS_TIMES = {
    ("S", "A"): 10,
    ("S", "B"): 15,
    ("S", "C"): 20,
    ("A", "B"): 5,
    ("A", "C"): 25,
    ("B", "C"): 10,
}

UNLOAD_MINUTES = 5


@pytest.fixture
def matrix() -> DistanceMatrix:
    m = DistanceMatrix()
    for (source, target), minutes in ETALONAS_TIMES.items():
        m.add(source, target, minutes)
    return m


@pytest.fixture
def unload() -> int:
    return UNLOAD_MINUTES


@pytest.fixture
def etalono_uzsakymai() -> list[Order]:
    return [
        Order("1", "C", "client_a"),
        Order("2", "A", "client_a"),
        Order("3", "B", "client_a"),
    ]
