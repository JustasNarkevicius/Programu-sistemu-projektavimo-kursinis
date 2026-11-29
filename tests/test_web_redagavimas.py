"""Streamlit sąsajos testai (AppTest): atsitiktinis generavimas ir redagavimas.

Tikrinamas pats sąsajos veikimas, o ne tik pagalbinės funkcijos:

* maršrutas generuojamas atsitiktinai ir jį galima generuoti iš naujo
  (mygtukas „🎲 Generuoti iš naujo“),
* generavimas nekartojamas be reikalo – redaguojant galutinę seką
  maršrutas nesugeneruojamas iš naujo,
* maršrutą galima redaguoti prieš generavimą ir po jo: tiek mygtukais
  („Žemyn“, „Atstatyti“), tiek lentelėje (``st.data_editor``).

Lentelės redagavimas tikrinamas imituojant naršyklės siunčiamą pakeitimą –
į ``session_state`` įrašoma ``edited_rows`` delta, kaip tai daro tikra
sąsaja. Regresija, kurią šie testai užrakina: anksčiau suredaguota seka
būdavo laikoma tik paties ``st.data_editor`` viduje, todėl bet kuris kitas
perpiešimas redagavimą numesdavo ir „Skirtumas nuo algoritmo“ vėl rodydavo
``+0 min``.

Tikėtinos trukmės imamos iš sąsajos saugomo rezultato
(`st.session_state["rezultatas"]`), o ne perskaičiuojamos, nes generavimas
yra atsitiktinis – taip tikrinama, kad sąsaja rodo būtent tai, ką
sugeneravo.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest

from kursinis.application.marsruto_servisas import RoutingService
from kursinis.domain.optimizer import move_stop
from kursinis.infrastructure.kliento_duomenys import ClientScopedRepository

ROOT = Path(__file__).resolve().parents[1]
APP_PATH = ROOT / "src" / "kursinis" / "web" / "app.py"
DATA_ROOT = ROOT / "data"
CLIENT = "client_a"
RESULTS = "rezultatas"


@pytest.fixture(autouse=True)
def _require_streamlit():
    pytest.importorskip("streamlit")


def run_app():
    """Paleidžia sąsają švariame seanse (kiekvienas testas – nuo nulio)."""
    from streamlit.testing.v1 import AppTest

    return AppTest.from_file(str(APP_PATH), default_timeout=120).run()


@pytest.fixture(scope="module")
def sample():
    """Pavyzdiniai duomenys ir pradinė (įvedimo tvarkos) seka."""
    repository = ClientScopedRepository(CLIENT, DATA_ROOT)
    orders = repository.load_orders()
    matrix = repository.load_matrix()
    service = RoutingService(unload_minutes=5)
    entry_sequence = ("S", *[order.address for order in orders], "S")

    return {
        "orders": orders,
        "matrix": matrix,
        "service": service,
        "entry_sequence": entry_sequence,
        "entry_minutes": service.route_minutes(orders, matrix, entry_sequence),
    }


def find(elements, label: str, key_prefix: str = ""):
    """Randa valdiklį pagal užrašą ir rakto pradžią (versija kinta)."""
    for element in elements:
        key = str(getattr(element, "key", "") or "")
        if element.label == label and key.startswith(key_prefix):
            return element
    raise AssertionError(f"Nerastas elementas {label!r} su raktu {key_prefix}*")


def metric_value(app, label: str) -> str:
    """Metrikos reikšmė be vienetų, kad būtų galima lyginti su skaičiumi."""
    for metric in app.metric:
        if metric.label == label:
            return str(metric.value).replace(" min", "").strip()
    raise AssertionError(f"Nerasta metrika {label!r}")


def editor_key(app, prefix: str) -> str:
    for editor in app.data_editor:
        if str(editor.key).startswith(prefix):
            return str(editor.key)
    raise AssertionError(f"Nerastas redaktorius {prefix}*")


def editor_stops(app, prefix: str) -> list[str]:
    """Lentelės redaktoriaus eilučių (adresų) sąrašas."""
    key = editor_key(app, prefix)
    for editor in app.data_editor:
        if str(editor.key) == key:
            return [str(value) for value in editor.value["Adresas"].tolist()]
    raise AssertionError(f"Nerastas redaktorius {prefix}*")


def result_of(app) -> dict[str, Any]:
    """Sąsajos saugomas paskutinis generavimo rezultatas."""
    return app.session_state[RESULTS]


def edit_rows(app, prefix: str, edits: dict[int, dict[str, str]]) -> None:
    """Imituoja naršyklės redagavimą: tos pačios formos delta kaip iš UI."""
    app.session_state[editor_key(app, prefix)] = {
        "edited_rows": edits,
        "added_rows": [],
        "deleted_rows": [],
    }
    app.run()
    assert not list(app.exception)


def generate(app):
    find(app.button, "Optimizuoti maršrutą").click().run()
    assert not list(app.exception)
    return app


def regenerate(app):
    find(app.button, "🎲 Generuoti iš naujo").click().run()
    assert not list(app.exception)
    return app


def swap_first_two_rows(app, prefix: str) -> list[str]:
    """Sukeičia pirmas dvi lentelės eilutes (kaip tai daro naudotojas)."""
    rows = editor_stops(app, prefix)
    edit_rows(app, prefix, {0: {"Adresas": rows[1]}, 1: {"Adresas": rows[0]}})
    return rows


# --- Redagavimas PRIEŠ generavimą ----------------------------------------


def test_pradine_seka_yra_atsitiktine_visu_uzsakymu_permutacija(sample):
    """Pradinė seka – atsitiktinė visų užsakymų tvarka, o ne CSV įvedimo eilė."""
    app = run_app()

    assert not list(app.exception)
    stops = editor_stops(app, "pradinis")
    assert sorted(stops) == sorted(order.address for order in sample["orders"])
    base = tuple(app.session_state["pradinis_atsitiktinis"])
    assert base[0] == "S" and base[-1] == "S"
    assert sorted(base[1:-1]) == sorted(stops)
    expected_minutes = sample["service"].route_minutes(
        sample["orders"], sample["matrix"], ("S", *stops, "S")
    )
    assert f"{expected_minutes} min" in " ".join(info.value for info in app.info)


def test_stoteles_perkelimas_i_apacia_perskaiciuoja_pradine_seka(sample):
    """„Žemyn“ sukeičia kaimynines pradinės sekos stoteles ir perskaičiuoja trukmę."""
    app = run_app()
    stops = editor_stops(app, "pradinis")
    expected_sequence = move_stop(("S", *stops, "S"), 1, 1)
    expected_minutes = sample["service"].route_minutes(
        sample["orders"], sample["matrix"], expected_sequence
    )

    find(app.button, "Žemyn", "pradinis_down_").click().run()

    assert not list(app.exception)
    assert editor_stops(app, "pradinis") == list(expected_sequence[1:-1])
    assert app.code[0].value == " -> ".join(expected_sequence)
    assert f"{expected_minutes} min" in " ".join(info.value for info in app.info)
    assert any("rankiniu būdu" in info.value for info in app.info)


def test_pradines_sekos_atstatymas_grazina_pradini_atsitiktini_marstruta():
    """„Atstatyti“ grąžina pirminę atsitiktinę pradinę seką."""
    app = run_app()
    generated = editor_stops(app, "pradinis")
    find(app.button, "Žemyn", "pradinis_down_").click().run()
    assert editor_stops(app, "pradinis") != generated

    find(app.button, "Atstatyti", "pradinis_reset_").click().run()

    assert not list(app.exception)
    assert editor_stops(app, "pradinis") == generated
    assert app.code[0].value == " -> ".join(("S", *generated, "S"))


def test_optimizavimo_mygtukas_naudoja_redaguota_pradine_seka(sample):
    """„Optimizuoti maršrutą“ naudoja rodomą (gal ir paredaguotą) pradinę seką."""
    app = run_app()
    find(app.button, "Žemyn", "pradinis_down_").click().run()
    edited = editor_stops(app, "pradinis")

    app = generate(app)

    result = result_of(app)
    assert tuple(result["initial_sequence"]) == ("S", *edited, "S")
    expected_minutes = sample["service"].route_minutes(
        sample["orders"], sample["matrix"], ("S", *edited, "S")
    )
    assert int(result["initial_minutes"]) == expected_minutes
    assert editor_stops(app, "pradinis") == edited


@pytest.mark.parametrize("pakeitimas", ["pradine_seka", "iskrovimo_trukme"])
def test_pakeitus_duomenis_prasoma_generuoti_marstruta_is_naujo(pakeitimas):
    """Pakeitus pradinę seką ar iškrovimo trukmę, senas rezultatas nerodomas."""
    app = generate(run_app())

    if pakeitimas == "pradine_seka":
        find(app.button, "Žemyn", "pradinis_down_").click().run()
    else:
        unload_input = next(
            element
            for element in app.number_input
            if element.label.startswith("Iškrovimo trukmė")
        )
        unload_input.set_value(7).run()

    assert not list(app.exception)
    assert all(
        not str(editor.key).startswith("galutinis") for editor in app.data_editor
    )
    assert any("generuokite maršrutą iš naujo" in info.value for info in app.info)


def test_pakeitus_klienta_pradine_seka_generuojama_is_naujo():
    """Pakeitus klientą, pradinė seka generuojama iš naujo (ne svetimi adresai)."""
    app = run_app()
    first_base = tuple(app.session_state["pradinis_atsitiktinis"])

    client_select = next(
        element for element in app.selectbox if element.label == "Klientas"
    )
    client_select.set_value("client_b").run()

    assert not list(app.exception)
    new_base = tuple(app.session_state["pradinis_atsitiktinis"])
    assert new_base != first_base
    assert sorted(new_base[1:-1]) == sorted(editor_stops(app, "pradinis"))
    assert all(
        order not in new_base for order in ("Seimyniskiu g. 3", "Pylimo g. 18")
    )


# --- Atsitiktinis generavimas -------------------------------------------


def test_generavimas_sukuria_marstruta_ir_redaguojama_galine_seka():
    """Po generavimo rodoma algoritmo seka, kurią galima redaguoti, ir sėkla."""
    app = generate(run_app())

    result = result_of(app)
    assert isinstance(result["seed"], int)
    assert result["algorithm_minutes"] <= result["initial_minutes"]
    assert metric_value(app, "Optimizuotas maršrutas") == str(
        result["algorithm_minutes"]
    )
    assert editor_stops(app, "galutinis") == list(result["algorithm_sequence"][1:-1])
    assert str(result["seed"]) in " ".join(caption.value for caption in app.caption)


def test_mygtukas_generuoti_is_naujo_duoda_nauja_marstruta():
    """„Generuoti iš naujo“ duoda naują seką ir naują sėklą."""
    app = generate(run_app())
    first = dict(result_of(app))

    regenerate(app)
    second = dict(result_of(app))

    assert second["seed"] != first["seed"]
    assert second["algorithm_sequence"] != first["algorithm_sequence"]
    assert second["algorithm_minutes"] <= second["initial_minutes"]
    assert editor_stops(app, "galutinis") == list(second["algorithm_sequence"][1:-1])


def test_generavimas_is_naujo_atnaujina_ir_pradine_seka(sample):
    """„🎲 Generuoti iš naujo“ keičia ir pradinę (bazinę) seką."""
    app = generate(run_app())
    first_base = tuple(result_of(app)["initial_sequence"])

    regenerate(app)
    second_base = tuple(result_of(app)["initial_sequence"])

    assert second_base != first_base
    assert sorted(second_base[1:-1]) == sorted(order.address for order in sample["orders"])
    assert editor_stops(app, "pradinis") == list(second_base[1:-1])
    assert editor_stops(app, "galutinis") == list(
        result_of(app)["algorithm_sequence"][1:-1]
    )


def test_galines_sekos_redagavimas_nesugeneruoja_marstruto_is_naujo():
    """Redagavimas neturi kurti naujo atsitiktinio maršruto – sėkla nesikeičia."""
    app = generate(run_app())
    before = dict(result_of(app))

    find(app.button, "Žemyn", "galutinis_down_").click().run()

    after = result_of(app)
    assert after["seed"] == before["seed"]
    assert tuple(after["algorithm_sequence"]) == tuple(before["algorithm_sequence"])


# --- Redagavimas PO generavimo ------------------------------------------


def test_galine_seka_gali_buti_redaguojama_po_generavimo(sample):
    """„Žemyn“ galutinėje sekoje perskaičiuoja trukmę ir skirtumą nuo algoritmo."""
    app = generate(run_app())
    result = result_of(app)
    algorithm_sequence = tuple(result["algorithm_sequence"])
    algorithm_minutes = int(result["algorithm_minutes"])
    expected_sequence = move_stop(algorithm_sequence, 1, 1)
    expected_minutes = sample["service"].manual_route(
        sample["orders"],
        sample["matrix"],
        expected_sequence,
        initial_sequence=tuple(result["initial_sequence"]),
        client_id=CLIENT,
    ).total_minutes

    find(app.button, "Žemyn", "galutinis_down_").click().run()

    assert not list(app.exception)
    assert editor_stops(app, "galutinis") == list(expected_sequence[1:-1])
    assert metric_value(app, "Galutinis maršrutas") == str(expected_minutes)
    assert metric_value(app, "Skirtumas nuo algoritmo") == (
        f"{expected_minutes - algorithm_minutes:+d}"
    )
    assert app.code[-1].value == " -> ".join(expected_sequence)


def test_galines_sekos_atstatymas_grazina_algoritmo_marstruta():
    """„Atstatyti“ grąžina algoritmo seką, o skirtumas vėl tampa +0."""
    app = generate(run_app())
    algorithm_sequence = tuple(result_of(app)["algorithm_sequence"])
    algorithm_minutes = int(result_of(app)["algorithm_minutes"])
    find(app.button, "Žemyn", "galutinis_down_").click().run()

    find(app.button, "Atstatyti", "galutinis_reset_").click().run()

    assert not list(app.exception)
    assert editor_stops(app, "galutinis") == list(algorithm_sequence[1:-1])
    assert metric_value(app, "Galutinis maršrutas") == str(algorithm_minutes)
    assert metric_value(app, "Skirtumas nuo algoritmo") == "+0"
    assert any("nekeistas" in caption.value for caption in app.caption)


# --- Lentelės redagavimas (``edited_rows`` delta) ------------------------


def test_lenteles_redagavimas_iskart_keicia_skirtumo_metrika(sample):
    """Sukeistos dvi lentelės eilutės iškart keičia „Skirtumas nuo algoritmo“."""
    app = generate(run_app())
    result = dict(result_of(app))
    rows = editor_stops(app, "galutinis")
    assert metric_value(app, "Skirtumas nuo algoritmo") == "+0"

    expected_sequence = ("S", rows[1], rows[0], *rows[2:], "S")
    expected_minutes = sample["service"].manual_route(
        sample["orders"],
        sample["matrix"],
        expected_sequence,
        initial_sequence=tuple(result["initial_sequence"]),
        client_id=CLIENT,
    ).total_minutes

    swap_first_two_rows(app, "galutinis")

    assert editor_stops(app, "galutinis")[:2] == [rows[1], rows[0]]
    assert metric_value(app, "Galutinis maršrutas") == str(expected_minutes)
    assert metric_value(app, "Skirtumas nuo algoritmo") == (
        f"{expected_minutes - int(result['algorithm_minutes']):+d}"
    )


def test_lenteles_redagavimas_isimenamas_sesijos_busenoje():
    """Redagavimas įsimenamas, o ne paliekamas tik lentelės viduje."""
    app = generate(run_app())
    rows = editor_stops(app, "galutinis")

    swap_first_two_rows(app, "galutinis")

    assert app.session_state["galutinis_redaguotas"] == [rows[1], rows[0], *rows[2:]]


@pytest.mark.parametrize("perpiesimas", ["tuscias_perkrovimas", "kitas_valdiklis"])
def test_lenteles_redagavimas_islieka_perpiesus(perpiesimas):
    """Bet kuris perpiešimas (anksčiau jis numesdavo redagavimą) jo nepameta."""
    app = generate(run_app())
    rows = editor_stops(app, "galutinis")
    swap_first_two_rows(app, "galutinis")
    before = metric_value(app, "Skirtumas nuo algoritmo")
    assert before != "+0"

    if perpiesimas == "tuscias_perkrovimas":
        app.run()
    else:
        find(app.checkbox, "Rodyti maršruto detales").uncheck().run()

    assert not list(app.exception)
    assert editor_stops(app, "galutinis")[:2] == [rows[1], rows[0]]
    assert metric_value(app, "Skirtumas nuo algoritmo") == before


def test_antras_lenteles_redagavimas_taikomas_viena_karta():
    """Antras redagavimas taikomas įsimintai sekai, o ne dvigubai senajai."""
    app = generate(run_app())
    rows = editor_stops(app, "galutinis")
    swap_first_two_rows(app, "galutinis")
    stored = app.session_state["galutinis_redaguotas"]
    assert stored[:2] == [rows[1], rows[0]]

    edit_rows(app, "galutinis", {2: {"Adresas": rows[3]}, 3: {"Adresas": rows[2]}})

    assert app.session_state["galutinis_redaguotas"] == [
        rows[1],
        rows[0],
        rows[3],
        rows[2],
        *rows[4:],
    ]


def test_tuscias_lenteles_langelis_rodomas_kaip_klaida():
    """Ištrintas adresas rodo klaidą, o ne tyliai palieka +0 min."""
    app = generate(run_app())
    rows = editor_stops(app, "galutinis")

    edit_rows(app, "galutinis", {0: {"Adresas": ""}})

    assert any("Klaida" in error.value for error in list(app.error) + list(app.exception))
    assert all(metric.label != "Skirtumas nuo algoritmo" for metric in app.metric)
    assert rows[0] not in editor_stops(app, "galutinis")


# --- Maršrutų peržiūra ir stotelių suskaidymas ----------------------------


def test_marstrutu_perziura_po_generavimo_rodo_irasa():
    """Po generavimo atsiranda „Maršrutų peržiūra“ su vienu įrašu."""
    app = generate(run_app())
    result = result_of(app)

    history = app.session_state["istorija"]
    assert len(history) == 1
    assert history[0]["Sėkla"] == result["seed"]
    assert history[0]["Optimizuotas (min)"] == result["algorithm_minutes"]
    assert history[0]["Pradinis (min)"] == result["initial_minutes"]
    assert any(
        "Maršrutų peržiūra" in str(markdown.value) for markdown in app.markdown
    ) or any("Maršrutų peržiūra" in str(subheader.value) for subheader in app.subheader)


def test_marstrutu_perziura_pildoma_kiekvienu_generavimu():
    """Kiekvienas „Generuoti iš naujo“ prideda naują įrašą (naujausias pirmas)."""
    app = generate(run_app())
    first_seed = result_of(app)["seed"]

    regenerate(app)
    regenerate(app)

    history = app.session_state["istorija"]
    assert len(history) == 3
    assert [row["Nr."] for row in history] == [3, 2, 1]
    assert history[-1]["Sėkla"] == first_seed


def test_stoteliu_lentele_turi_keliones_ir_iskrovimo_stulpelius():
    """Stotelių lentelė rodo kelionę, iškrovimą ir kaupiamąjį laiką."""
    app = generate(run_app())
    result = result_of(app)

    frames = list(app.dataframe)
    assert frames, "lentelių sąsajoje nėra"
    stops = next(
        frame.value for frame in frames if "Iš viso (min)" in list(frame.value.columns)
    )

    assert list(stops.columns) == [
        "Nr.",
        "Taškas",
        "Tipas",
        "Užsakymai",
        "Kelionė (min)",
        "Iškrovimas (min)",
        "Iš viso (min)",
    ]
    assert int(stops["Iš viso (min)"].iloc[-1]) == result["algorithm_minutes"]
    assert int(stops["Užsakymai"].iloc[0]) == 0
    assert stops["Tipas"].iloc[0] == "Sandėlis"
