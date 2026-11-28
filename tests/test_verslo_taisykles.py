"""Paslaugos lygio testai: verslo taisyklės ir pavyzdiniai duomenys."""

from __future__ import annotations

from pathlib import Path

import pytest

from kursinis.application.marsruto_servisas import RoutingService
from kursinis.domain.errors import InvalidInitialRouteError
from kursinis.domain.models import Order
from kursinis.infrastructure.kliento_duomenys import ClientScopedRepository

DATA_ROOT = Path(__file__).resolve().parents[1] / "data"


def test_stage_one_example_improves_80_to_60(matrix, etalono_uzsakymai):
    """I etapo pavyzdys (matrica A/B/C): 80 min -> 60 min.

    Tikrinama su fixture duomenimis, o ne su CSV, kad pavyzdys liktų
    stabilus nepriklausomai nuo pavyzdinių duomenų dydžio. Pradinė seka
    nurodoma aiškiai, nes be jos sąsaja ima **atsitiktinę** pradinę seką
    (žr. ``test_atsitiktinis_generavimas.py``) ir 80 min būtų nebūtina.
    """
    service = RoutingService(unload_minutes=5)
    initial_sequence = (
        "S",
        *[order.address for order in etalono_uzsakymai],
        "S",
    )
    assert service.route_minutes(etalono_uzsakymai, matrix, initial_sequence) == 80

    route = service.optimize(
        "client_a",
        etalono_uzsakymai,
        matrix,
        initial_sequence=initial_sequence,
        seed=1,
    )

    assert route.sequence == ("S", "A", "B", "C", "S")
    assert route.total_minutes == 60
    assert route.improved is True


def test_client_a_sample_data_improves_route():
    """client_a pavyzdiniai duomenys: 20 užsakymų, maršrutas sutrumpėja."""
    repository = ClientScopedRepository("client_a", DATA_ROOT)
    orders = repository.load_orders()
    matrix = repository.load_matrix()

    assert len(orders) == 20

    service = RoutingService(unload_minutes=5)
    initial_sequence = ("S", *[order.address for order in orders], "S")
    initial_minutes = service.route_minutes(orders, matrix, initial_sequence)

    route = service.optimize("client_a", orders, matrix)

    assert route.total_minutes < initial_minutes
    assert route.improved is True
    assert len(route.sequence) == 22  # S + 20 adresų + S


def test_client_b_sample_data_improves_route():
    """client_b pavyzdiniai duomenys: 12 miestų, maršrutas sutrumpėja."""
    repository = ClientScopedRepository("client_b", DATA_ROOT)
    orders = repository.load_orders()
    matrix = repository.load_matrix()

    assert len(orders) == 12

    route = RoutingService().optimize("client_b", orders, matrix)

    assert route.improved is True
    assert len(route.sequence) == 14


def test_rules_route_starts_and_ends_at_warehouse():
    """1 taisyklė: maršrutas prasideda ir pasibaigia sandėlyje."""
    repository = ClientScopedRepository("client_b", DATA_ROOT)
    route = RoutingService().optimize(
        "client_b", repository.load_orders(), repository.load_matrix()
    )

    assert route.sequence[0] == "S"
    assert route.sequence[-1] == "S"


def test_rules_every_address_visited_once():
    """3 taisyklė: kiekvienas pristatymo adresas aplankomas vieną kartą."""
    repository = ClientScopedRepository("client_a", DATA_ROOT)
    orders = repository.load_orders()
    route = RoutingService().optimize(
        "client_a", orders, repository.load_matrix()
    )

    stops = route.sequence[1:-1]
    assert len(stops) == len(set(stops))
    assert set(stops) == {order.address for order in orders}


def test_rules_result_not_longer_than_initial():
    """2 taisyklė: rezultatas niekada ilgesnis už pradinį."""
    repository = ClientScopedRepository("client_b", DATA_ROOT)
    orders = repository.load_orders()
    matrix = repository.load_matrix()
    service = RoutingService()

    initial = ("S", *[order.address for order in orders], "S")
    route = service.optimize("client_b", orders, matrix)

    assert route.total_minutes <= service.route_minutes(orders, matrix, initial)


def test_explicit_initial_route_is_used_as_baseline(matrix):
    """Nurodžius pradinį maršrutą, jis naudojamas kaip palyginimo bazė."""
    orders = [
        Order("1", "A", "client_a"),
        Order("2", "B", "client_a"),
        Order("3", "C", "client_a"),
    ]
    service = RoutingService()

    route = service.optimize(
        "client_a", orders, matrix, initial_sequence=("S", "C", "A", "B", "S")
    )

    assert route.sequence == ("S", "A", "B", "C", "S")
    assert route.total_minutes == 60
    assert route.improved is True


def test_initial_route_must_match_orders(matrix):
    """Pradinis maršrutas su svetimu adresu atmetamas."""
    orders = [
        Order("1", "A", "client_a"),
        Order("2", "B", "client_a"),
    ]

    with pytest.raises(InvalidInitialRouteError):
        RoutingService().optimize(
            "client_a", orders, matrix, initial_sequence=("S", "A", "C", "S")
        )
