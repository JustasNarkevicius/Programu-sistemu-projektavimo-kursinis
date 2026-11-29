"""Maršruto redagavimo (prieš ir po optimizavimo) testai.

Tikrinama:
* stotelės perkėlimas domeno lygiu (:func:`move_stop`),
* rankiniu būdu redaguoto maršruto priėmimas ir vertinimas
  (:meth:`RoutingService.manual_route`),
* sąsajos pagalbinės funkcijos, kurios sprendžia, ką rodyti.
"""

from __future__ import annotations

from kursinis.application.marsruto_servisas import RoutingService
from kursinis.domain.optimizer import move_stop

# --- Domenas: vienos stotelės perkėlimas ---------------------------------


def test_stoteles_perkelimas_keicia_tik_kaimynines_stoteles():
    """Perkėlimas keičia tik dviejų kaimyninių stotelių tvarką."""
    assert move_stop(("S", "A", "B", "C", "S"), 1, 1) == ("S", "B", "A", "C", "S")
    assert move_stop(("S", "A", "B", "C", "S"), 2, -1) == ("S", "B", "A", "C", "S")
    assert move_stop(("S", "A", "B", "C", "S"), 3, -1) == ("S", "A", "C", "B", "S")


# --- Paslauga: rankiniu būdu redaguotas maršrutas ------------------------


def test_rankinis_marstrutas_vertinamas_pagal_ta_pacia_taisykle(
    matrix, etalono_uzsakymai
):
    """Rankinis maršrutas S -> A -> B -> C vertinamas kaip 60 min."""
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
    """Prastesnis rankinis maršrutas priimamas, bet ``improved=False``.

    Verslo taisyklė „rezultatas neturi būti ilgesnis už pradinį“ automatinei
    optimizacijai yra privaloma, o rankiniam redagavimui – tik įspėjimas,
    todėl maršrutas negrąžinamas atgal, bet pažymimas kaip nepagerintas.
    """
    service = RoutingService(unload_minutes=5)

    route = service.manual_route(
        etalono_uzsakymai,
        matrix,
        ("S", "C", "A", "B", "S"),
        initial_sequence=("S", "A", "B", "C", "S"),
    )

    assert route.total_minutes == 80
    assert route.improved is False
