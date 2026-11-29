"""Pagrindinio modulio testai: optimizavimas ir laiko skaičiavimas."""

from __future__ import annotations

from collections import Counter

from kursinis.domain.models import DistanceMatrix, RouteStep
from kursinis.domain.optimizer import (
    initial_route,
    nearest_neighbor_route,
    route_breakdown,
    route_minutes,
    select_best_route,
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
    assert nearest_neighbor_route(["A", "B"], m) == ("S", "A", "B", "S")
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


# --- Maršruto suskaidymas: kelionė + iškrovimas = kaupiamasis laikas ------


def test_suskaidymas_rodo_kiekvienos_atkarpos_laika(matrix, unload):
    """S -> A -> B -> C -> S suskaidomas į keturias atkarpas po 15 min."""
    steps = route_breakdown(("S", "A", "B", "C", "S"), matrix, unload)

    assert [step.address for step in steps] == ["A", "B", "C", "S"]
    assert [step.travel_minutes for step in steps] == [10, 5, 10, 20]
    assert [step.unload_minutes for step in steps] == [5, 5, 5, 0]
    assert [step.total_minutes for step in steps] == [15, 25, 40, 60]
    assert steps[-1].total_minutes == route_minutes(
        ("S", "A", "B", "C", "S"), matrix, unload
    )


def test_suskaidymas_vienodam_adresui_skiria_du_iskrovimus(matrix, unload):
    """A, B, B, C: vienas aplankymas B, bet iškrovimas 10 min, iš viso 65 min.

    Konkretus skaičiavimas, suderintas su vieno aplankymo taisykle:
    S->A 10 + iškrovimas 5 = 15; A->B 5 + iškrovimas 2 x 5 = 30;
    B->C 10 + iškrovimas 5 = 45; C->S 20 = 65 min.
    """
    deliveries = Counter(["A", "B", "B", "C"])
    steps = route_breakdown(("S", "A", "B", "C", "S"), matrix, unload, deliveries)

    assert steps[1].address == "B"
    assert steps[1].unload_minutes == 10
    assert [step.total_minutes for step in steps] == [15, 30, 45, 65]
    assert steps[-1].total_minutes == 65


def test_suskaidymas_tusciam_marstrutui_neturi_atkarpu(matrix, unload):
    """Maršrutas be judėjimo (S -> S) neturi atkarpų, o laikas lieka 0."""
    assert route_breakdown(("S", "S"), matrix, unload) == [
        RouteStep(index=1, address="S", travel_minutes=0, unload_minutes=0,
                  total_minutes=0)
    ]
    assert route_minutes(("S",), matrix, unload) == 0


# --- 2-oji verslo taisyklė: vienas sprendimas visiems kandidatams --------


def test_is_keliu_kandidatu_parenkamas_trumpiausias(matrix, unload):
    """Iš trijų kandidatų grąžinamas trumpiausias (S -> A -> B -> C, 60 min).

    Kandidatai specialiai skirtingo ilgio (60, 75 ir 80 min), kad rezultatas
    nepriklausytų nuo lygių reikšmių eiliškumo.
    """
    addresses = ["A", "B", "C"]
    deliveries = Counter(addresses)
    initial = ("S", "C", "A", "B", "S")  # 80 min

    route = select_best_route(
        initial,
        [
            ("S", "B", "A", "C", "S"),  # 80 min
            ("S", "A", "C", "B", "S"),  # 75 min
            ("S", "A", "B", "C", "S"),  # 60 min
        ],
        matrix,
        unload,
        deliveries,
    )

    assert route.sequence == ("S", "A", "B", "C", "S")
    assert route.total_minutes == 60
    assert route.improved is True


def test_ankstesnis_marstrutas_atmetamas_kai_prasoma_kito(matrix, unload):
    """``avoid_sequence`` atmeta ankstesnį sprendinį ir ima kitą kandidatą."""
    addresses = ["A", "B", "C"]
    deliveries = Counter(addresses)
    initial = ("S", "C", "A", "B", "S")
    candidates = [
        ("S", "A", "B", "C", "S"),  # 60 min – būtų geriausias
        ("S", "A", "C", "B", "S"),  # ilgesnis, bet kitas
    ]

    best = select_best_route(initial, candidates, matrix, unload, deliveries)
    other = select_best_route(
        initial,
        candidates,
        matrix,
        unload,
        deliveries,
        avoid_sequence=("S", "A", "B", "C", "S"),
    )

    assert best.sequence == ("S", "A", "B", "C", "S")
    assert other.sequence == ("S", "A", "C", "B", "S")
    assert other.total_minutes == 75


def test_tuscias_kandidatu_sarasas_grazina_pradine_seka(matrix, unload):
    """Be kandidatų grąžinama pradinė seka ir ``improved=False``."""
    route = select_best_route(("S", "A", "B", "S"), [], matrix, unload)

    assert route.sequence == ("S", "A", "B", "S")
    assert route.improved is False
