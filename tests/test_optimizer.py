"""Pagrindinio modulio testai: optimizavimas ir laiko skaičiavimas."""

from __future__ import annotations

from collections import Counter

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


