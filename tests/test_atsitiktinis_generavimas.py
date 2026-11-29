"""Atsitiktinio maršruto generavimo testai.

Maršrutas generuojamas **iš naujo kiekvieną kartą**: randomizuotas
artimiausias kaimynas su keliais paleidimais, 2-opt pagerinimu ir
atsitiktiniu kandidato parinkimu kokybės ribose. Testai tikrina, kad

* ta pati sėkla atkartoja tą patį maršrutą (reikia demonstravimui),
* sugeneruotas maršrutas niekada ne prastesnis už gryną artimiausią kaimyną.

Verslo taisyklės tikrinamos ``test_verslo_taisykles.py``, o generavimo
atsitiktinumas – ``test_uzsakymu_generavimas.py``.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from kursinis.application.marsruto_servisas import RoutingService
from kursinis.domain.optimizer import nearest_neighbor_route
from kursinis.infrastructure.kliento_duomenys import ClientScopedRepository

ROOT = Path(__file__).resolve().parents[1]
DATA_ROOT = ROOT / "data"


@pytest.fixture(scope="module")
def client_a():
    repository = ClientScopedRepository("client_a", DATA_ROOT)
    orders = repository.load_orders()
    matrix = repository.load_matrix()
    service = RoutingService(unload_minutes=5)
    initial = ("S", *[order.address for order in orders], "S")
    return {
        "client_id": "client_a",
        "orders": orders,
        "matrix": matrix,
        "service": service,
        "initial": initial,
        "initial_minutes": service.route_minutes(orders, matrix, initial),
    }


def generate(data: dict, seed: int | None = None):
    return data["service"].optimize(
        data["client_id"],
        data["orders"],
        data["matrix"],
        initial_sequence=data["initial"],
        seed=seed,
    )


def test_ta_pati_sekla_atkartoja_ta_pati_marstruta(client_a):
    """Sėkla leidžia atkartoti maršrutą (reikia demonstravimui ir testams)."""
    first = generate(client_a, seed=2026)
    second = generate(client_a, seed=2026)

    assert first.sequence == second.sequence
    assert first.total_minutes == second.total_minutes


def test_sugeneruotas_marstrutas_ne_prastesnis_uz_artimiausia_kaimyna(client_a):
    """2-opt ir keli paleidimai neturi duoti blogesnio rezultato už NN."""
    reference = client_a["service"].route_minutes(
        client_a["orders"],
        client_a["matrix"],
        nearest_neighbor_route(
            client_a["service"].delivery_addresses(client_a["orders"]),
            client_a["matrix"],
        ),
    )

    for seed in range(6):
        assert generate(client_a, seed=seed).total_minutes <= reference
