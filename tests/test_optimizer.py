"""Pagrindinio modulio testai: optimizavimas ir laiko skaičiavimas."""

from __future__ import annotations

from collections import Counter

from kursinis.domain.models import DistanceMatrix
from kursinis.domain.optimizer import (
    initial_route,
    nearest_neighbor_route,
    route_minutes,
    select_route,
)


def test_iprastas_atvejis_duoda_60_min_marstruta_s_a_b_c(matrix, unload):
    """Įprastas atvejis: S -> A -> B -> C -> S, tiksliai 60 min (I etapas).

    Pradinė seka imama iš I etapo (S -> C -> A -> B -> S, 80 min), todėl
    rezultatas pagerinamas. Jei pradinė seka jau būtų S -> A -> B -> C,
    ``improved`` būtų ``False`` – žr. atskirą lygaus ilgio testą.
    """
    addresses = ["A", "B", "C"]
    deliveries = Counter(addresses)

    initial = ("S", "C", "A", "B", "S")
    optimized = nearest_neighbor_route(addresses, matrix)
    route = select_route(initial, optimized, matrix, unload, deliveries)

    assert route.sequence == ("S", "A", "B", "C", "S")
    assert route.total_minutes == 60
    assert route.improved is True


def test_pradine_ivedimo_seka_c_a_b_uztrunka_80_min(matrix, unload):
    """Pradinis neoptimizuotas S -> C -> A -> B -> S užtrunka 80 min."""
    initial = ("S", "C", "A", "B", "S")
    assert route_minutes(initial, matrix, unload) == 80


def test_laikas_yra_keliones_ir_iskrovimo_suma(matrix, unload):
    """60 min = 45 min kelionės + 3 x 5 min iškrovimo."""
    sequence = ("S", "A", "B", "C", "S")
    assert route_minutes(sequence, matrix, unload) == 45 + 15


def test_sandelio_iskrovimas_neskaiciuojamas(matrix, unload):
    """Sandėlis nėra pristatymo taškas – iškrovimas jam neskaičiuojamas."""
    without_stops = route_minutes(("S", "S"), matrix, unload)
    assert without_stops == 0


def test_jau_optimalus_marstrutas_grazinamas_nepakeistas(matrix, unload):
    """Ribinis atvejis: pradinis maršrutas jau optimalus."""
    addresses = ["A", "B", "C"]
    deliveries = Counter(addresses)

    initial = ("S", "A", "B", "C", "S")  # jau trumpiausia įmanoma seka
    optimized = nearest_neighbor_route(addresses, matrix)
    route = select_route(initial, optimized, matrix, unload, deliveries)

    assert route.sequence == initial
    assert route.total_minutes == 60
    assert route.improved is False


def test_prastesnis_kandidatas_atmetamas_grazinama_pradine_seka(unload):
    """Jei heuristikos rezultatas prastesnis, grąžinamas pradinis maršrutas."""
    m = DistanceMatrix()
    # Artimiausias kaimynas iš S nuėjęs į B pakliūva į spąstus ir grįžta ilgiau.
    m.add("S", "A", 1)
    m.add("S", "B", 2)
    m.add("A", "B", 100)

    initial = ("S", "A", "B", "S")  # 1 + 100 + 2 = 103 kelionė
    heuristic = nearest_neighbor_route(["A", "B"], m)  # S -> A -> B -> S
    worse_candidate = ("S", "B", "A", "S")

    route = select_route(initial, worse_candidate, m, unload)

    assert route.sequence == initial
    assert route.improved is False
    assert route.total_minutes == 103 + 10


def test_vienodo_ilgio_kandidatas_nepakeicia_pradines_sekos(matrix, unload):
    """Jei rezultatas tokio pat ilgio, grąžinama pradinė seka."""
    addresses = ["A", "B", "C"]
    deliveries = Counter(addresses)
    initial = ("S", "A", "B", "C", "S")

    # Simetriška matrica: A->B->C ir C->B->A kainuoja tiek pat.
    reverse = ("S", "C", "B", "A", "S")
    route = select_route(initial, reverse, matrix, unload, deliveries)

    assert route.sequence == initial
    assert route.total_minutes == 60
    assert route.improved is False


def test_vienodi_adresai_vienas_aplankymas_du_iskrovimai(matrix, unload):
    """Du užsakymai tuo pačiu adresu: vienas aplankymas, du iškrovimai."""
    # Užsakymų tvarka: A, B, B, C -> B ir B lieka greta, sekoje B kartojasi vieną kartą.
    addresses = ["A", "B", "B", "C"]
    unique = list(dict.fromkeys(addresses))
    deliveries = Counter(addresses)

    initial = initial_route(unique)
    optimized = nearest_neighbor_route(unique, matrix)
    route = select_route(initial, optimized, matrix, unload, deliveries)

    assert route.sequence == ("S", "A", "B", "C", "S")
    assert route.sequence.count("B") == 1
    # Kelionė 45 min + iškrovimas: A(5) + B(2x5=10) + C(5) = 20 min.
    assert deliveries["B"] == 2
    assert route.total_minutes == 45 + 20
    assert route.total_minutes == 65
