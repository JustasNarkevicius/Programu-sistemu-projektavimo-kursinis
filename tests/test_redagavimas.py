"""Maršruto redagavimo (prieš ir po optimizavimo) testai.

Tikrinama:
* stotelės perkėlimas domeno lygiu (:func:`move_stop`),
* rankiniu būdu redaguoto maršruto priėmimas ir vertinimas
  (:meth:`RoutingService.manual_route`),
* sąsajos pagalbinės funkcijos, kurios sprendžia, ką rodyti.
"""

from __future__ import annotations

import re

import pytest

from kursinis.application.marsruto_servisas import RoutingService
from kursinis.domain.errors import (
    CrossClientAccessError,
    InvalidInitialRouteError,
    UnknownAddressError,
)
from kursinis.domain.models import Order
from kursinis.domain.optimizer import move_stop
from kursinis.infrastructure.kliento_duomenys import ClientScopedRepository

# --- Domenas: vienos stotelės perkėlimas ---------------------------------


def test_stoteles_perkelimas_keicia_tik_kaimynines_stoteles():
    """Perkėlimas keičia tik dviejų kaimyninių stotelių tvarką."""
    assert move_stop(("S", "A", "B", "C", "S"), 1, 1) == ("S", "B", "A", "C", "S")
    assert move_stop(("S", "A", "B", "C", "S"), 2, -1) == ("S", "B", "A", "C", "S")
    assert move_stop(("S", "A", "B", "C", "S"), 3, -1) == ("S", "A", "C", "B", "S")


def test_perkelimas_uz_marstruto_ribu_sekos_nekeicia():
    """Kraštinės stotelės ir neteisingi numeriai palieka seką nepakeistą."""
    sequence = ("S", "A", "B", "C", "S")
    assert move_stop(sequence, 1, -1) == sequence
    assert move_stop(sequence, 3, 1) == sequence
    assert move_stop(sequence, 0, 1) == sequence
    assert move_stop(sequence, 4, -1) == sequence
    assert move_stop(sequence, 2, 0) == sequence


def test_perkelimas_marstrute_be_stoteliu_sekos_nekeicia():
    """Maršrutas be stotelių (S -> S) nekeičiamas ir nekraipo sandėlio."""
    assert move_stop(("S", "S"), 1, 1) == ("S", "S")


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


def test_rankinis_marstrutas_atmeta_trukstama_adresa(matrix, etalono_uzsakymai):
    """Jei redaguotoje sekoje trūksta užsakymo adreso, maršrutas atmetamas."""
    service = RoutingService(unload_minutes=5)

    with pytest.raises(InvalidInitialRouteError, match="trūksta adresų"):
        service.manual_route(etalono_uzsakymai, matrix, ("S", "A", "B", "S"))


def test_rankinis_marstrutas_atmeta_pasikartojanti_adresa(matrix, etalono_uzsakymai):
    """Taisyklė Nr. 3 galioja ir rankiniu būdu redaguotam maršrutui."""
    service = RoutingService(unload_minutes=5)

    with pytest.raises(InvalidInitialRouteError, match="vieną kartą"):
        service.manual_route(etalono_uzsakymai, matrix, ("S", "A", "A", "B", "S"))


def test_rankinis_marstrutas_atmeta_adresa_ne_is_matricos(etalono_uzsakymai):
    """Užsakymo adresas, kurio nėra matricoje, atmetamas ir redaguojant."""
    from kursinis.domain.models import DistanceMatrix

    matrix = DistanceMatrix()
    matrix.add("S", "A", 10)
    matrix.add("A", "B", 5)
    # 'C' yra užsakyme, bet ne matricoje.
    service = RoutingService(unload_minutes=5)

    with pytest.raises(UnknownAddressError, match="'C'"):
        service.manual_route(etalono_uzsakymai, matrix, ("S", "A", "B", "C", "S"))


def test_rankinis_marstrutas_atmeta_kito_kliento_uzsakyma(matrix):
    """Redaguojant maršrutą kito kliento užsakymas vis tiek atmetamas."""
    service = RoutingService(unload_minutes=5)
    orders = [
        Order("1", "A", "client_a"),
        Order("2", "B", "client_b"),
    ]

    with pytest.raises(CrossClientAccessError, match="client_b"):
        service.manual_route(orders, matrix, ("S", "A", "B", "S"), client_id="client_a")


def test_validate_route_priima_bet_kokia_uzsakymu_adresu_permutacija(
    matrix, etalono_uzsakymai
):
    """Bet kokia užsakymų adresų tvarka yra teisinga, o sąrašas – įvedimo tvarka."""
    service = RoutingService(unload_minutes=5)

    assert service.validate_route(etalono_uzsakymai, ("S", "B", "C", "A", "S")) == (
        "S",
        "B",
        "C",
        "A",
        "S",
    )
    assert service.delivery_addresses(etalono_uzsakymai) == ["C", "A", "B"]


# --- Sąsajos pagalbinės funkcijos ---------------------------------------


@pytest.fixture(scope="module")
def web_app():
    import importlib.util
    from pathlib import Path

    pytest.importorskip("streamlit")
    path = Path(__file__).resolve().parents[1] / "src" / "kursinis" / "web" / "app.py"
    spec = importlib.util.spec_from_file_location("kursinis_web_app_redagavimas", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_stops_to_sequence_apgaubia_sandeli_ir_praleidzia_tuscias_eilutes(web_app):
    """Tuščias lentelės langelis tampa „trūkstamu adresu“, o ne tuščiu adresu."""
    assert web_app.stops_to_sequence(["A", " ", "B"]) == ("S", "A", "B", "S")
    assert web_app.stops_to_sequence([]) == ("S", "S")


def test_column_values_palaiko_abiejus_redaktoriaus_tipus(web_app):
    """``st.data_editor`` gali grąžinti DataFrame arba sąrašą žodynų."""
    import pandas as pd

    frame = pd.DataFrame({"Adresas": ["A", "B"]})
    assert web_app.column_values(frame, "Adresas") == ["A", "B"]
    assert web_app.column_values([{"Adresas": "A"}, {"Adresas": "B"}], "Adresas") == [
        "A",
        "B",
    ]


def test_uzrasas_ispeja_kai_rankinis_marstrutas_ilgesnis_uz_pradini(web_app):
    """Ilgesnis už pradinį rezultatas rodomas kaip įspėjimas."""
    level, text = web_app.manual_edit_notice(60, 80, 60)

    assert level == "warning"
    assert "ilgesnis už pradinį" in text


def test_uzrasas_pranesa_apie_sutrumpinima(web_app):
    """Sutrumpėjęs maršrutas rodomas kaip sėkmė su sutaupytais minėmis."""
    level, text = web_app.manual_edit_notice(70, 60, 80)

    assert level == "success"
    assert "sutrumpino" in text and "10 min" in text


def test_uzrasas_ispeja_kai_redagavimas_pailgina_marstruta(web_app):
    """Rankinis redagavimas, pailginęs maršrutą, parodo įspėjimą."""
    level, text = web_app.manual_edit_notice(60, 70, 80)

    assert level == "warning"
    assert "pailgino" in text and "10 min" in text


def test_uzrasas_nerodomas_kai_nieko_nepakeista(web_app):
    """Be pakeitimų joks pranešimas nerodomas."""
    assert web_app.manual_edit_notice(60, 60, 80) is None


# --- CLI: redagavimas prieš ir po optimizavimo ---------------------------


def _cli(*arguments: str) -> int:
    from kursinis.cli.app import main as cli_main

    return cli_main(list(arguments))


@pytest.fixture(scope="module")
def pavyzdiniai():
    from pathlib import Path

    root = Path(__file__).resolve().parents[1] / "data"
    orders = ClientScopedRepository("client_a", root).load_orders()
    return root, [order.address for order in orders]


def test_cli_pradine_seka_gali_buti_redaguojama_pries_optimizavima(
    capsys, pavyzdiniai
):
    """``--initial-route`` leidžia kliento įvedimo tvarką pakeisti prieš optimizavimą."""
    root, addresses = pavyzdiniai
    edited = [addresses[1], addresses[0], *addresses[2:]]

    exit_code = _cli(
        "--client", "client_a", "--data", str(root), "--initial-route", ",".join(edited)
    )
    output = capsys.readouterr().out

    assert exit_code == 0
    assert f"Pradinis:        S -> {edited[0]} -> {edited[1]}" in output


def test_cli_galine_seka_pakeicia_algoritmo_rezultata(capsys, pavyzdiniai):
    """Redagavimas po optimizavimo: rankinė seka pakeičia algoritmo rezultatą."""
    root, addresses = pavyzdiniai

    exit_code = _cli(
        "--client",
        "client_a",
        "--data",
        str(root),
        "--initial-route",
        ",".join(addresses),
        "--final-route",
        ",".join(addresses),
    )
    output = capsys.readouterr().out

    assert exit_code == 0
    assert "Galutinis:       S -> Seimyniskiu g. 3" in output
    assert "0 min (rankinis maršrutas nepagerino pradinio)" in output
    assert "redaguotas rankiniu būdu" in output


def test_cli_pradine_seka_atsitiktine_bet_atkartojama_su_sekla(capsys, pavyzdiniai):
    """Be ``--initial-route`` bazė generuojama atsitiktinai, o sėkla ją atkartoja."""
    root, addresses = pavyzdiniai
    arguments = ["--client", "client_a", "--data", str(root), "--seed", "777"]

    _cli(*arguments)
    first = capsys.readouterr().out
    _cli(*arguments)
    second = capsys.readouterr().out

    assert first == second
    match = re.search(r"Pradinis: +S -> (.+?) +(\d+) min", first)
    assert match, first
    stops = [part.strip() for part in match.group(1).split("->")][:-1]
    assert set(stops) == set(addresses)
    assert len(stops) == len(addresses)


def test_cli_neteisinga_galine_seka_atmetama(capsys, pavyzdiniai):
    """Nepilna ``--final-route`` seka baigiasi klaidos pranešimu."""
    root, addresses = pavyzdiniai

    exit_code = _cli(
        "--client", "client_a", "--data", str(root), "--final-route", addresses[0]
    )
    captured = capsys.readouterr()

    assert exit_code == 1
    assert "Klaida: Neteisingas maršrutas" in captured.err
    assert "trūksta adresų" in captured.err


def test_cli_json_pranesa_apie_rankin_redagavima(capsys, pavyzdiniai):
    """``--json`` išvestyje pažymima, kad maršrutas redaguotas rankiniu būdu."""
    import json

    root, addresses = pavyzdiniai

    _cli(
        "--client", "client_a", "--data", str(root), "--json",
        "--final-route", ",".join(addresses),
    )
    payload = json.loads(capsys.readouterr().out)

    assert payload["manually_edited"] is True
    assert payload["optimized_route"] == ["S", *addresses, "S"]


# --- CLI: pradinės sekos režimas ir maršruto suskaidymas ------------------


def test_cli_initial_order_csv_naudoja_ivedimo_tvarka(capsys, pavyzdiniai):
    """``--initial-order csv`` atkartoja lyginimo bazinę liniją (CSV eilę)."""
    root, addresses = pavyzdiniai

    exit_code = _cli(
        "--client", "client_a", "--data", str(root), "--initial-order", "csv"
    )
    output = capsys.readouterr().out

    assert exit_code == 0
    assert f"Pradinis:        S -> {addresses[0]} -> {addresses[1]}" in output


def test_cli_initial_order_csv_atkartoja_tuos_pacius_skaicius(capsys, pavyzdiniai):
    """Su ta pačia sėkla ir CSV tvarka rezultatas pakartojamas 1:1."""
    root, _ = pavyzdiniai
    arguments = [
        "--client", "client_a", "--data", str(root),
        "--initial-order", "csv", "--seed", "0",
    ]

    _cli(*arguments)
    first = capsys.readouterr().out
    _cli(*arguments)
    second = capsys.readouterr().out

    assert first == second
    assert "Pradinis:        S -> Seimyniskiu g. 3" in first
    assert "679 min" in first


def test_cli_steps_parodo_kelione_ir_iskrovima(capsys, pavyzdiniai):
    """``--steps`` atspausdina kiekvienos atkarpos kelionę ir iškrovimą."""
    root, addresses = pavyzdiniai

    exit_code = _cli(
        "--client", "client_a", "--data", str(root),
        "--initial-order", "csv", "--seed", "0", "--steps",
    )
    output = capsys.readouterr().out

    assert exit_code == 0
    assert "Kelionė" in output and "Iškrovimas" in output
    assert "SANDĖLIS" in output
    # client_a užsakymai – po vieną adresui, todėl kiekviena stotelė turi „1 užs.“
    stop_rows = [line for line in output.splitlines() if "užs.)" in line]
    assert stop_rows
    assert all("(1 užs.)" in line for line in stop_rows)
    assert output.rstrip().splitlines()[-1].split()[-1].isdigit()


def test_cli_json_turi_marstruto_suskaidyma(capsys, pavyzdiniai):
    """``--json`` išvestyje yra ``steps`` su kaupiamuoju laiku."""
    import json
    from itertools import pairwise

    root, addresses = pavyzdiniai

    _cli(
        "--client", "client_a", "--data", str(root), "--json",
        "--initial-order", "csv", "--seed", "0",
    )
    payload = json.loads(capsys.readouterr().out)

    assert payload["initial_order"] == "csv"
    steps = payload["steps"]
    assert len(steps) == len(addresses) + 1
    assert steps[-1]["address"] == "S"
    assert steps[-1]["total_minutes"] == payload["optimized_minutes"]
    assert all(
        step["total_minutes"] == prev["total_minutes"]
        + step["travel_minutes"]
        + step["unload_minutes"]
        for prev, step in pairwise(steps)
    )
