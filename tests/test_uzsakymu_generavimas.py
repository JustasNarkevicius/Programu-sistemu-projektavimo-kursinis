"""Atsitiktinių užsakymų generavimo iš didelės bibliotekos testai.

Tikrinama:

* biblioteka tikrai didelė ir visi jos adresai yra bendroje matricoje,
* kiekvienas generavimas duoda **naujus** užsakymus tam pačiam klientui,
* generavimą galima kviesti kiek nori kartų (ir sąsajoje) prieš maršruto
  optimizavimą,
* sugeneruoti užsakymai iš karto tinka maršrutui: laikosi visų verslo
  taisyklių ir nepraranda kliento atskyrimo.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from kursinis.application.marsruto_servisas import RoutingService
from kursinis.application.uzsakymu_generatorius import DEFAULT_COUNT, OrderGenerator
from kursinis.domain.errors import CrossClientAccessError, OrderGenerationError
from kursinis.infrastructure.kliento_duomenys import ClientScopedRepository
from kursinis.infrastructure.uzsakymu_biblioteka import OrderLibrary

ROOT = Path(__file__).resolve().parents[1]
DATA_ROOT = ROOT / "data"
APP_PATH = ROOT / "src" / "kursinis" / "web" / "app.py"
CLIENTS = ("client_a", "client_b")

ORDERS = "uzsakymai"
RESULTS = "rezultatas"


@pytest.fixture(scope="module")
def library() -> OrderLibrary:
    return OrderLibrary(DATA_ROOT)


@pytest.fixture(scope="module")
def generator(library: OrderLibrary) -> OrderGenerator:
    return OrderGenerator(library)


@pytest.fixture(scope="module")
def matrix():
    return ClientScopedRepository("client_a", DATA_ROOT).load_matrix()


def ids(orders) -> list[str]:
    return [order.order_id for order in orders]


# --- Biblioteka ----------------------------------------------------------


def test_uzsakymu_biblioteka_didele_ir_turi_daug_adresu(library: OrderLibrary):
    """Biblioteka – didelė: šimtai užsakymų ir daugybė skirtingų adresų."""
    assert library.size >= 300
    assert len(library.addresses()) >= 100


def test_visi_bibliotekos_adresai_yra_bendroje_matricoje(library: OrderLibrary, matrix):
    """Bibliotekoje nėra adresų, kurių matrica nežinotų (kitaip maršrutas lūžtų)."""
    unknown = sorted(address for address in library.addresses() if not matrix.has(address))

    assert unknown == []


def test_bibliotekos_uzsakymu_id_unikalus(library: OrderLibrary):
    """Užsakymų identifikatoriai bibliotekoje nesikartoja."""
    order_ids = ids(library.load())

    assert len(order_ids) == len(set(order_ids))


def test_bibliotekoje_yra_keli_uzsakymai_tam_paciam_adresui(library: OrderLibrary):
    """Keli užsakymai tam pačiam adresui – realu ir tikrina vienodų adresų taisyklę."""
    counts: dict[str, int] = {}
    for order in library.load():
        counts[order.address] = counts.get(order.address, 0) + 1

    assert max(counts.values()) >= 2


# --- Generavimas ---------------------------------------------------------


@pytest.mark.parametrize("count", [1, DEFAULT_COUNT, 40])
def test_generavimas_grazina_prasytu_uzsakymu_skaiciu(generator, count):
    """Sugeneruojama lygiai tiek užsakymų, kiek paprašyta (be pakartojimų)."""
    generated = generator.generate("client_a", count)

    assert len(generated.orders) == count
    assert len(set(ids(generated.orders))) == count


def test_sugeneruoti_uzsakymai_priskiriami_pasirinktam_klientui(generator):
    """Biblioteka klientų nepažįsta – klientas priskiriamas generuojant."""
    for client_id in CLIENTS:
        generated = generator.generate(client_id, 8)

        assert {order.client_id for order in generated.orders} == {client_id}


def test_kiekvienas_generavimas_duoda_naujus_uzsakymus(generator):
    """Kiekvienas kvietimas – nauja atsitiktinė imtis (generuoti galima kiek nori)."""
    draws = [frozenset(ids(generator.generate("client_a", 12).orders)) for _ in range(5)]

    assert len(set(draws)) == len(draws)


def test_skirtingos_seklos_parenka_skirtingus_uzsakymus(generator):
    """Skirtingos sėklos – skirtingos imtys (imtis imama be pakartojimų)."""
    first = ids(generator.generate("client_a", 6, seed=1).orders)
    second = ids(generator.generate("client_a", 6, seed=2).orders)

    assert first != second


def test_generavimas_atkartojamas_su_ta_pacia_sekla(generator):
    """Sėkla leidžia atkartoti tą pačią imtį (demonstracija ir testai)."""
    first = generator.generate("client_a", 10, seed=2026)
    second = generator.generate("client_a", 10, seed=2026)

    assert ids(first.orders) == ids(second.orders)
    assert first.seed == second.seed == 2026


@pytest.mark.parametrize("count", [0, -1])
def test_generavimas_atmeta_nepozityvu_uzsakymu_skaiciu(generator, count):
    """Užsakyti 0 ar mažiau užsakymų negalima."""
    with pytest.raises(OrderGenerationError, match="bent 1"):
        generator.generate("client_a", count)


def test_generavimas_atmeta_didesni_skaiciu_nei_biblioteka(
    generator, library: OrderLibrary
):
    """Negalima prašyti daugiau užsakymų, nei jų yra bibliotekoje."""
    with pytest.raises(OrderGenerationError, match="bibliotekoje"):
        generator.generate("client_a", library.size + 1)


def test_generavimas_atmeta_tuscia_kliento_id(generator):
    """Kliento identifikatorius privalomas."""
    with pytest.raises(OrderGenerationError, match="klientas"):
        generator.generate("  ", 5)


# --- Sugeneruoti užsakymai tinka maršrutui -------------------------------


@pytest.mark.parametrize("client_id", CLIENTS)
def test_sugeneruoti_uzsakymai_tinka_marsruto_optimizavimui(
    generator, matrix, client_id
):
    """Sugeneruoti užsakymai iškart tinka maršrutui ir laikosi taisyklių."""
    generated = generator.generate(client_id, 12)
    service = RoutingService(unload_minutes=5)

    route = service.optimize(client_id, generated.orders, matrix, seed=7)

    stops = route.sequence[1:-1]
    assert route.sequence[0] == "S" and route.sequence[-1] == "S"
    assert len(stops) == len(set(stops))
    assert set(stops) == {order.address for order in generated.orders}
    assert route.total_minutes <= service.route_minutes(
        generated.orders,
        matrix,
        ("S", *[order.address for order in generated.orders], "S"),
    )


def test_sugeneruoti_uzsakymai_laikosi_kliento_atskyrimo(generator, matrix):
    """Sugeneruoti kito kliento užsakymai neapdorojami svetamame kontekste."""
    foreign = generator.generate("client_b", 5).orders

    with pytest.raises(CrossClientAccessError, match="client_b"):
        RoutingService().optimize("client_a", foreign, matrix)


def test_generate_new_niekada_nepakartoja_ankstesnes_imties(generator: OrderGenerator):
    """``generate_new`` garantuoja, kad imtis skirsis nuo ankstesnės.

    Taisyklė „kiekvienas generavimas duoda naujus užsakymus“ priklauso
    aplikacijos sluoksniui, o ne sąsajai, todėl tikrinama tiesiogiai.
    """
    previous: set[str] = set()
    for _ in range(5):
        generated = generator.generate_new(
            "client_a", DEFAULT_COUNT, previous, seed=2026
        )
        current = {order.order_id for order in generated.orders}
        assert current != previous
        previous = current


def test_generate_new_laikosi_uzsakymo_skaiciaus_ir_kliento(generator: OrderGenerator):
    """Nauja imtis vis tiek turi prašytą kiekį ir prašyto kliento žymą."""
    generated = generator.generate_new("client_b", 7, set(), seed=7)

    assert len(generated.orders) == 7
    assert {order.client_id for order in generated.orders} == {"client_b"}
    assert generated.seed is not None


def test_generate_new_su_maza_biblioteka_negriauna_generavimo(tmp_path):
    """Kai biblioteka maža, kitos imties surinkti negalima – grąžinama be klaidos."""
    library_file = tmp_path / "orders_library.csv"
    library_file.write_text(
        "order_id,address\nB-1,Aguonu g. 5\nB-2,Aguonu g. 5\n", encoding="utf-8"
    )
    small = OrderGenerator(OrderLibrary(tmp_path))
    first = small.generate_new("client_a", 2, set(), seed=1)

    second = small.generate_new(
        "client_a", 2, {order.order_id for order in first.orders}, seed=2
    )

    assert {order.order_id for order in second.orders} == {"B-1", "B-2"}
    assert second.seed is not None


# --- Sąsaja: generavimas prieš optimizavimą ------------------------------


@pytest.fixture(autouse=True)
def _require_streamlit():
    pytest.importorskip("streamlit")


def run_app():
    from streamlit.testing.v1 import AppTest

    return AppTest.from_file(str(APP_PATH), default_timeout=120).run()


def find(elements, label: str, key_prefix: str = ""):
    for element in elements:
        key = str(getattr(element, "key", "") or "")
        if element.label == label and key.startswith(key_prefix):
            return element
    raise AssertionError(f"Nerastas elementas {label!r} su raktu {key_prefix}*")


def current_orders(app) -> list:
    return list(app.session_state[ORDERS])


def test_sasaja_pradzioje_rodo_pavyzdinius_uzsakymus():
    """Iš pradžių rodomi pavyzdiniai kliento užsakymai, o ne atsitiktiniai."""
    app = run_app()
    expected = ClientScopedRepository("client_a", DATA_ROOT).load_orders()

    assert not list(app.exception)
    assert ids(current_orders(app)) == ids(expected)
    assert app.session_state["uzsakymu_sekla"] is None


def test_mygtukas_generuoti_pakeicia_uzsakymus_atsitiktine_imtimi():
    """„Generuoti naujus užsakymus“ įkelia atsitiktinę imtį, o ne pavyzdinius."""
    app = run_app()
    sample = ids(current_orders(app))

    find(app.button, "🎲 Generuoti naujus užsakymus").click().run()

    assert not list(app.exception)
    generated = current_orders(app)
    assert len(generated) == 12
    assert ids(generated) != sample
    assert all(order.order_id.startswith("B-") for order in generated)
    assert app.session_state["uzsakymu_sekla"] is not None


def test_uzsakymus_galima_generuoti_daug_kartu_is_eiles():
    """Mygtuką galima spausti kiek nori kartų – kiekviena imtis nauja."""
    app = run_app()
    selections = []

    for _ in range(4):
        find(app.button, "🎲 Generuoti naujus užsakymus").click().run()
        assert not list(app.exception)
        selections.append(frozenset(ids(current_orders(app))))

    assert len(set(selections)) == len(selections)


def test_marstrutas_skaiciuojamas_is_sugeneruotu_uzsakymu():
    """Sugeneravus užsakymus, maršrutas skaičiuojamas būtent iš jų."""
    app = run_app()
    count_input = next(
        element
        for element in app.number_input
        if element.label == "Užsakymų skaičius generavimui"
    )
    count_input.set_value(8).run()
    find(app.button, "🎲 Generuoti naujus užsakymus").click().run()
    generated = current_orders(app)
    assert len(generated) == 8

    find(app.button, "Optimizuoti maršrutą").click().run()

    assert not list(app.exception)
    result = app.session_state[RESULTS]
    assert set(result["initial_sequence"][1:-1]) == {
        order.address for order in generated
    }


def test_nauji_uzsakymai_panaikina_ankstesni_marstruta():
    """Pakeitus užsakymus, senas maršrutas nebenaudojamas."""
    app = run_app()
    find(app.button, "Optimizuoti maršrutą").click().run()
    assert app.session_state[RESULTS] is not None

    find(app.button, "🎲 Generuoti naujus užsakymus").click().run()

    assert not list(app.exception)
    assert app.session_state.get(RESULTS) is None


def test_pavyzdinius_uzsakymus_galima_grazinti():
    """Sugeneravus atsitiktinius, pavyzdinius užsakymus galima susigrąžinti."""
    app = run_app()
    find(app.button, "🎲 Generuoti naujus užsakymus").click().run()

    find(app.button, "Pavyzdiniai užsakymai (CSV)").click().run()

    assert not list(app.exception)
    expected = ClientScopedRepository("client_a", DATA_ROOT).load_orders()
    assert ids(current_orders(app)) == ids(expected)
    assert app.session_state["uzsakymu_sekla"] is None
