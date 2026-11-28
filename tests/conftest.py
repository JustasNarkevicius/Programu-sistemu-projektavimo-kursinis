"""Bendri testų fixture'ai."""

from __future__ import annotations

import pytest

from kursinis.domain.models import DistanceMatrix

#: I etapo projektavimo dokumente pateikta kelionės laikų matrica.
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
