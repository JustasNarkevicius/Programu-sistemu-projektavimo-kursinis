from __future__ import annotations

from kursinis.application.marsruto_servisas import RoutingService
from kursinis.domain.optimizer import move_stop


def test_stoteles_perkelimas_keicia_tik_kaimynines_stoteles():
    assert move_stop(("S", "A", "B", "C", "S"), 1, 1) == ("S", "B", "A", "C", "S")
    assert move_stop(("S", "A", "B", "C", "S"), 2, -1) == ("S", "B", "A", "C", "S")
    assert move_stop(("S", "A", "B", "C", "S"), 3, -1) == ("S", "A", "C", "B", "S")


def test_rankinis_marstrutas_vertinamas_pagal_ta_pacia_taisykle(
    matrix, etalono_uzsakymai
):
    service = RoutingService(unload_minutes=5)

    route = service.manual_route(
        etalono_uzsakymai,
        matrix,
        ("S", "A", "B", "C", "S"),
        initial_sequence=("S", "C", "A", "B", "S"),
    )

    assert route.sequence == ("S", "A", "B", "C", "S")
    assert route.total_minutes == 60
    assert route.improved is True


def test_ilgesnis_rankinis_marstrutas_priimamas_bet_pazymimas_nepagerintu(
    matrix, etalono_uzsakymai
):
    service = RoutingService(unload_minutes=5)

    route = service.manual_route(
        etalono_uzsakymai,
        matrix,
        ("S", "C", "A", "B", "S"),
        initial_sequence=("S", "A", "B", "C", "S"),
    )

    assert route.total_minutes == 80
    assert route.improved is False
