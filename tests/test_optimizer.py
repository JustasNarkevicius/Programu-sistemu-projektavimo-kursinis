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
    addresses = ["A", "B", "C"]
    deliveries = Counter(addresses)

    initial = ("S", "C", "A", "B", "S")
    optimized = nearest_neighbor_route(addresses, matrix)
    route = select_route(initial, optimized, matrix, unload, deliveries)

    assert route.sequence == ("S", "A", "B", "C", "S")
    assert route.total_minutes == 60
    assert route.improved is True


def test_jau_optimalus_marstrutas_grazinamas_nepakeistas(matrix, unload):
    addresses = ["A", "B", "C"]
    deliveries = Counter(addresses)

    initial = ("S", "A", "B", "C", "S")
    optimized = nearest_neighbor_route(addresses, matrix)
    route = select_route(initial, optimized, matrix, unload, deliveries)

    assert route.sequence == initial
    assert route.total_minutes == 60
    assert route.improved is False


def test_vienodo_ilgio_kandidatas_nepakeicia_pradines_sekos(matrix, unload):
    addresses = ["A", "B", "C"]
    deliveries = Counter(addresses)
    initial = ("S", "A", "B", "C", "S")

    reverse = ("S", "C", "B", "A", "S")
    route = select_route(initial, reverse, matrix, unload, deliveries)

    assert route.sequence == initial
    assert route.total_minutes == 60
    assert route.improved is False


def test_vienodi_adresai_vienas_aplankymas_du_iskrovimai(matrix, unload):
    addresses = ["A", "B", "B", "C"]
    unique = list(dict.fromkeys(addresses))
    deliveries = Counter(addresses)

    initial = initial_route(unique)
    optimized = nearest_neighbor_route(unique, matrix)
    route = select_route(initial, optimized, matrix, unload, deliveries)

    assert route.sequence == ("S", "A", "B", "C", "S")
    assert route.sequence.count("B") == 1
    assert deliveries["B"] == 2
    assert route.total_minutes == 45 + 20
    assert route.total_minutes == 65


def test_suskaidymas_rodo_kiekvienos_atkarpos_laika(matrix, unload):
    steps = route_breakdown(("S", "A", "B", "C", "S"), matrix, unload)

    assert [step.address for step in steps] == ["A", "B", "C", "S"]
    assert [step.travel_minutes for step in steps] == [10, 5, 10, 20]
    assert [step.unload_minutes for step in steps] == [5, 5, 5, 0]
    assert [step.total_minutes for step in steps] == [15, 25, 40, 60]
    assert steps[-1].total_minutes == route_minutes(
        ("S", "A", "B", "C", "S"), matrix, unload
    )


def test_suskaidymas_vienodam_adresui_skiria_du_iskrovimus(matrix, unload):
    deliveries = Counter(["A", "B", "B", "C"])
    steps = route_breakdown(("S", "A", "B", "C", "S"), matrix, unload, deliveries)

    assert steps[1].address == "B"
    assert steps[1].unload_minutes == 10
    assert [step.total_minutes for step in steps] == [15, 30, 45, 65]
    assert steps[-1].total_minutes == 65


def test_is_keliu_kandidatu_parenkamas_trumpiausias(matrix, unload):
    addresses = ["A", "B", "C"]
    deliveries = Counter(addresses)
    initial = ("S", "C", "A", "B", "S")

    route = select_best_route(
        initial,
        [
            ("S", "B", "A", "C", "S"),
            ("S", "A", "C", "B", "S"),
            ("S", "A", "B", "C", "S"),
        ],
        matrix,
        unload,
        deliveries,
    )

    assert route.sequence == ("S", "A", "B", "C", "S")
    assert route.total_minutes == 60
    assert route.improved is True
