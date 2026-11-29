"""Našumo kriterijaus testas (I etapo 4 skyrius: 500 adresų per 5 s)."""

from __future__ import annotations

import random
import time

import pytest

from kursinis.application.marsruto_servisas import RoutingService
from kursinis.domain.models import DistanceMatrix, Order

MAX_ADDRESSES = 500
TIME_LIMIT_SECONDS = 5.0


@pytest.mark.slow
def test_500_adresu_marstrutas_apskaiciuojamas_per_5_sekundes():
    """Maksimalus 500 adresų maršrutas apskaičiuojamas greičiau nei per 5 s."""
    rng = random.Random(2026)
    addresses = [f"P{i}" for i in range(MAX_ADDRESSES)]

    matrix = DistanceMatrix()
    for address in addresses:
        matrix.add("S", address, rng.randint(1, 60))
    for i, source in enumerate(addresses):
        for target in addresses[i + 1 :]:
            matrix.add(source, target, rng.randint(1, 90))

    orders = [Order(str(i), address, "bench") for i, address in enumerate(addresses)]

    started = time.perf_counter()
    route = RoutingService().optimize("bench", orders, matrix)
    elapsed = time.perf_counter() - started

    assert len(route.sequence) - 2 == MAX_ADDRESSES
    assert route.sequence[0] == "S" and route.sequence[-1] == "S"
    assert elapsed < TIME_LIMIT_SECONDS, f"užtruko {elapsed:.2f} s"
