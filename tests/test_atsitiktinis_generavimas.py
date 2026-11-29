"""Atsitiktinio maršruto generavimo testai.

Maršrutas generuojamas **iš naujo kiekvieną kartą**: randomizuotas
artimiausias kaimynas su keliais paleidimais, 2-opt pagerinimu ir
atsitiktiniu kandidato parinkimu kokybės ribose. Testai tikrina, kad

* ta pati sėkla atkartoja tą patį maršrutą, o skirtingos – skirtingus,
* generavimas iš naujo tikrai duoda naują maršrutą,
* visos verslo taisyklės (S -> ... -> S, vieną kartą, ne ilgiau už pradinį)
  galioja kiekvienam sugeneruotam maršrutui,
* pradinė (bazinė) seka imama atsitiktinė.
"""

from __future__ import annotations

import random
from pathlib import Path

import pytest

from kursinis.application.marsruto_servisas import RoutingService
from kursinis.domain.optimizer import nearest_neighbor_route, random_initial_route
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


@pytest.fixture(scope="module")
def client_b():
    repository = ClientScopedRepository("client_b", DATA_ROOT)
    orders = repository.load_orders()
    matrix = repository.load_matrix()
    service = RoutingService(unload_minutes=5)
    initial = ("S", *[order.address for order in orders], "S")
    return {
        "client_id": "client_b",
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


@pytest.mark.parametrize("data_fixture", ["client_a", "client_b"])
def test_skirtingos_seklos_duoda_skirtingus_marsrutus(request, data_fixture):
    """Skirtingos sėklos duoda skirtingus maršrutus – generavimas atsitiktinis."""
    data = request.getfixturevalue(data_fixture)
    sequences = {generate(data, seed=seed).sequence for seed in range(8)}

    assert len(sequences) >= 2, (
        f"{data_fixture}: visos 8 sėklos davė tą patį maršrutą – "
        "generavimas nebėra atsitiktinis"
    )


def test_kartojamas_generavimas_duoda_naujus_marsrutus(client_a):
    """Kiekvienas generavimas be sėklos – naujas bandymas."""
    sequences = [generate(client_a).sequence for _ in range(3)]

    assert len(set(sequences)) >= 2


def test_kiekvienas_sugeneruotas_marstrutas_laikosi_verslo_taisykliu(client_a):
    """Kiekvienas sugeneruotas maršrutas: S...S, be pakartojimų, ne ilgesnis už pradinį."""
    addresses = {order.address for order in client_a["orders"]}

    for seed in range(6):
        route = generate(client_a, seed=seed)

        assert route.sequence[0] == "S" and route.sequence[-1] == "S"
        stops = route.sequence[1:-1]
        assert len(stops) == len(set(stops))
        assert set(stops) == addresses
        assert route.total_minutes <= client_a["initial_minutes"]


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


def test_pavyzdiniu_duomenu_marstrutas_vis_dar_pagerinamas(client_b):
    """Atsitiktinis generavimas nepanaikina pagerinimo pavyzdiniuose duomenyse."""
    for seed in range(4):
        route = generate(client_b, seed=seed)

        assert route.improved is True
        assert route.total_minutes < client_b["initial_minutes"]


@pytest.mark.parametrize("addresses", [5, 20, 500])
def test_paleidimu_skaicius_mazeja_didejant_marstrutui(addresses):
    """Paleidimų skaičius mažėja didėjant maršrutui (našumo kriterijus)."""
    restarts = RoutingService.restarts_for(addresses)

    assert 4 <= restarts <= 24
    assert RoutingService.restarts_for(500) <= RoutingService.restarts_for(5)


# --- Pradinis maršrutas generuojamas atsitiktinai ------------------------


def test_atsitiktine_pradine_seka_yra_visu_uzsakymu_permutacija(etalono_uzsakymai):
    """Atsitiktinė bazė – visi užsakymai, tik kita tvarka, ir ``S -> ... -> S``."""
    sequence = random_initial_route(
        [order.address for order in etalono_uzsakymai], random.Random(1)
    )

    assert sequence[0] == "S" and sequence[-1] == "S"
    assert sorted(sequence[1:-1]) == ["A", "B", "C"]


def test_atsitiktine_pradine_seka_gali_skirtis_nuo_ivedimo_tvarkos(etalono_uzsakymai):
    """Bent viena sėkla duoda kitą tvarką nei užsakymų įvedimo seka."""
    addresses = [order.address for order in etalono_uzsakymai]
    sequences = {
        random_initial_route(addresses, random.Random(seed)) for seed in range(10)
    }

    assert len(sequences) > 1
    assert ("S", *addresses, "S") in sequences


def test_be_pradines_sekos_imama_atsitiktine_baze(matrix, etalono_uzsakymai):
    """Be pradinės sekos bazė imama atsitiktinė – todėl ``improved`` kinta.

    Fixture matricoje geriausias maršrutas yra 60 min, o atsitiktinė bazė
    kartais jau būna optimali (tada ``improved=False``), kartais – ne.
    """
    service = RoutingService(unload_minutes=5)
    routes = [
        service.optimize("client_a", etalono_uzsakymai, matrix, seed=seed)
        for seed in range(10)
    ]

    assert {route.improved for route in routes} == {True, False}
    for route in routes:
        assert sorted(route.sequence[1:-1]) == ["A", "B", "C"]
        assert route.total_minutes == 60
