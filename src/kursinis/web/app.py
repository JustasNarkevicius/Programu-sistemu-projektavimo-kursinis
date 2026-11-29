"""Streamlit sąsaja.

Sąsaja tik surenka įvestį ir parodo rezultatą – visos verslo taisyklės
lieka :mod:`kursinis.application` ir :mod:`kursinis.domain` sluoksniuose.

Paleidimas::

    uv run streamlit run src/kursinis/web/app.py

Sąsajos eiga:

1. Užsakymai – pavyzdiniai kliento (``orders.csv``) arba **sugeneruoti iš
   didelės bibliotekos** mygtuku „🎲 Generuoti naujus užsakymus“. Generuoti
   galima kiek nori kartų; kiekvienas paspaudimas duoda naują atsitiktinę
   imtį.
2. Pradinis maršrutas – atsitiktinė visų užsakymų tvarka, kurią galima
   redaguoti (lentelė + „Aukštyn“ / „Žemyn“ / „Atstatyti“).
3. Maršrutas generuojamas mygtuku „Optimizuoti maršrutą“, o „🎲 Generuoti iš
   naujo“ duoda kitą atsitiktinį sprendinį.
4. Galutinę seką taip pat galima redaguoti rankiniu būdu.
"""

from __future__ import annotations

import random
import sys
from pathlib import Path

import pandas as pd
import streamlit as st

# Leidžia paleisti ``streamlit run src/kursinis/web/app.py`` be įdiegto paketo.
SRC = Path(__file__).resolve().parents[2]
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from kursinis.application.marsruto_servisas import RoutingService  # noqa: E402
from kursinis.application.uzsakymu_generatorius import OrderGenerator  # noqa: E402
from kursinis.domain.errors import RouteError  # noqa: E402
from kursinis.domain.models import (  # noqa: E402
    WAREHOUSE_KEY,
    DistanceMatrix,
    Order,
    Route,
    RouteStep,
)
from kursinis.domain.optimizer import move_stop, random_initial_route  # noqa: E402
from kursinis.infrastructure.kliento_duomenys import (  # noqa: E402
    ClientScopedRepository,
)
from kursinis.infrastructure.uzsakymu_biblioteka import OrderLibrary  # noqa: E402

DATA_ROOT = Path(__file__).resolve().parents[3] / "data"

#: ``st.session_state`` raktai, kuriuos naudoja sąsaja.
RESULTS = "rezultatas"
INITIAL_BASE = "pradinis_atsitiktinis"
ORDERS = "uzsakymai"
HISTORY = "istorija"

#: Kiek paskutinių generavimų rodoma „Maršrutų peržiūroje“.
HISTORY_LIMIT = 20


@st.cache_data(show_spinner=False)
def available_clients(data_root: str) -> list[str]:
    """Klientai = poaplankiai, turintys ``orders.csv``.

    Kelionės laikų matrica yra bendra (``<data_root>/travel_times.csv``),
    todėl kliento kataloge ieškoma tik užsakymų.
    """
    root = Path(data_root)
    if not root.is_dir():
        return []
    return sorted(
        folder.name
        for folder in root.iterdir()
        if folder.is_dir() and (folder / "orders.csv").is_file()
    )


@st.cache_data(show_spinner=False)
def library_size(data_root: str) -> int:
    """Kiek užsakymų yra bendroje bibliotekoje (rodoma sąsajoje)."""
    try:
        return OrderLibrary(data_root).size
    except RouteError:
        return 0


@st.cache_data(show_spinner=False)
def load_matrix(data_root: str, client_id: str) -> DistanceMatrix:
    """Bendra kelionės laikų matrica (nuskaitoma vieną kartą)."""
    return ClientScopedRepository(client_id, data_root).load_matrix()


def format_route(sequence: tuple[str, ...]) -> str:
    return " -> ".join(sequence)


def route_stop_rows(
    sequence: tuple[str, ...],
    steps: list[RouteStep] | None = None,
    orders: list[Order] | None = None,
) -> list[dict[str, object]]:
    """Stotelių lentelė; sandėlis žymimas atskirai.

    Perdavus ``steps`` (maršruto suskaidymą), pridedami kelionės, iškrovimo
    ir kaupiamojo laiko stulpeliai – taip matoma, iš ko susideda bendra
    trukmė, įskaitant iškrovimą už kiekvieną to paties adreso užsakymą.
    """
    per_address: dict[str, int] = {}
    for order in orders or []:
        per_address[order.address] = per_address.get(order.address, 0) + 1
    step_of = {step.index: step for step in steps or []}

    rows: list[dict[str, object]] = []
    for index, stop in enumerate(sequence):
        is_warehouse = stop == WAREHOUSE_KEY
        row: dict[str, object] = {
            "Nr.": index + 1,
            "Taškas": stop,
            "Tipas": "Sandėlis" if is_warehouse else "Pristatymas",
        }
        step = step_of.get(index) if index > 0 else None
        if steps is not None:
            row["Užsakymai"] = 0 if is_warehouse else per_address.get(stop, 0)
            row["Kelionė (min)"] = step.travel_minutes if step else 0
            row["Iškrovimas (min)"] = step.unload_minutes if step else 0
            row["Iš viso (min)"] = step.total_minutes if step else 0
        rows.append(row)
    return rows


def history_row(number: int, result: dict[str, object]) -> dict[str, object]:
    """Vienas „Maršrutų peržiūra“ sąrašo įrašas iš generavimo rezultato."""
    initial_minutes = int(result["initial_minutes"])  # type: ignore[arg-type]
    algorithm_minutes = int(result["algorithm_minutes"])  # type: ignore[arg-type]
    return {
        "Nr.": number,
        "Sėkla": result["seed"],
        "Užsakymų": result["orders"],
        "Pradinis (min)": initial_minutes,
        "Optimizuotas (min)": algorithm_minutes,
        "Sutaupyta (min)": initial_minutes - algorithm_minutes,
        "Pagerintas": "taip" if result["improved"] else "ne",
    }


def remember_route(
    history: list[dict[str, object]],
    result: dict[str, object],
) -> list[dict[str, object]]:
    """Grąžina atnaujintą maršrutų peržiūros sąrašą (naujausias viršuje).

    Numeracija tęsiama, o ne perskaičiuojama, todėl iš sąrašo iškritus
    seniems įrašams generavimų numeriai nesusidvejina.
    """
    number = max((int(row["Nr."]) for row in history), default=0) + 1
    updated = [history_row(number, result), *history]
    return updated[:HISTORY_LIMIT]


def order_rows(orders: list[Order]) -> list[dict[str, object]]:
    """Užsakymų lentelė."""
    return [
        {
            "Užsakymo Nr.": order.order_id,
            "Adresas": order.address,
            "Klientas": order.client_id,
        }
        for order in orders
    ]


def stops_to_sequence(stops: list[str]) -> tuple[str, ...]:
    """Lentelės reikšmės -> seka ``S ... S`` (tuščios eilutės praleidžiamos)."""
    cleaned = [str(stop).strip() for stop in stops]
    return (WAREHOUSE_KEY, *[stop for stop in cleaned if stop], WAREHOUSE_KEY)


def column_values(table: object, column: str) -> list[str]:
    """``st.data_editor`` gražina DataFrame arba sąrašą žodynų."""
    if hasattr(table, "columns"):
        return [str(value) for value in table[column].tolist()]  # type: ignore[index]
    return [str(row[column]) for row in table]  # type: ignore[union-attr,index]


def manual_edit_notice(
    algorithm_minutes: int,
    manual_minutes: int,
    initial_minutes: int,
) -> tuple[str, str] | None:
    """Ką pasakyti apie rankiniu būdu suredaguotą galutinę seką."""
    if manual_minutes == algorithm_minutes:
        return None

    if manual_minutes > initial_minutes:
        return (
            "warning",
            f"Rankinis maršrutas ({manual_minutes} min) ilgesnis už pradinį "
            f"({initial_minutes} min) – patikrinkite seką.",
        )

    change = manual_minutes - algorithm_minutes
    if change < 0:
        return (
            "success",
            f"Rankinis redagavimas sutrumpino maršrutą {abs(change)} min.",
        )
    return (
        "warning",
        f"Rankinis redagavimas pailgino maršrutą {change} min.",
    )


def generate_route(
    service: RoutingService,
    client_id: str,
    orders: list[Order],
    matrix: DistanceMatrix,
    initial_sequence: tuple[str, ...],
    avoid_sequence: tuple[str, ...] | None = None,
) -> dict[str, object]:
    """Sugeneruoja maršrutą ir viską, ko reikia sąsajai atvaizduoti."""
    seed = random.randrange(1, 1_000_000)
    route: Route = service.optimize(
        client_id=client_id,
        orders=orders,
        matrix=matrix,
        initial_sequence=initial_sequence,
        seed=seed,
        avoid_sequence=avoid_sequence,
    )
    return {
        "seed": seed,
        "client_id": client_id,
        "orders": len(orders),
        "initial_sequence": tuple(initial_sequence),
        "initial_minutes": service.route_minutes(orders, matrix, initial_sequence),
        "algorithm_sequence": route.sequence,
        "algorithm_minutes": route.total_minutes,
        "improved": route.improved,
        "unload_minutes": service.unload_minutes,
    }


def _move_controls(
    prefix: str,
    sequence: tuple[str, ...],
    version: int,
    reset_sequence: tuple[str, ...],
) -> tuple[str, ...] | None:
    """Aukštyn / Žemyn / Atstatyti mygtukai vienai maršruto lentelei."""
    stops = sequence[1:-1]
    if not stops:
        return None

    labels = [f"{index}. {address}" for index, address in enumerate(stops, start=1)]
    selected = st.selectbox(
        "Stotelė",
        options=list(range(1, len(stops) + 1)),
        format_func=lambda number: labels[number - 1],
        key=f"{prefix}_stotele_{version}",
    )

    up_column, down_column, reset_column = st.columns(3)
    if up_column.button("Aukštyn", key=f"{prefix}_up_{selected}"):
        return move_stop(sequence, int(selected), -1)
    if down_column.button("Žemyn", key=f"{prefix}_down_{selected}"):
        return move_stop(sequence, int(selected), 1)
    if reset_column.button("Atstatyti", key=f"{prefix}_reset_{version}"):
        return reset_sequence
    return None


def _remember(
    prefix: str,
    stops: list[str],
    previous: list[str],
    version: int,
    state_key: str,
) -> None:
    """Įsimena lentelėje suredaguotą seką ir perpiešia sąsają.

    ``st.data_editor`` redagavimą laiko tik savo viduje (kaip pakeitimų
    sąrašą), todėl be šio žingsnio bet kuris kitas perpiešimas (mygtukas,
    šoninio meniu pakeitimas) redagavimą numestų ir „Skirtumas nuo
    algoritmo“ vėl taptų ``+0 min``. Todėl pakeitimas įrašomas į
    ``st.session_state`` ir lentelė perkuriama su nauju raktu – taip
    rodoma seka ir skaičiuojama seka niekada neišsiskiria.
    """
    if list(stops) == list(previous):
        return

    st.session_state[state_key] = list(stops)
    st.session_state[f"{prefix}_versija"] = version + 1
    st.rerun()


def main() -> None:
    st.set_page_config(
        page_title="Maršrutų optimizavimas",
        page_icon="Truck",
        layout="wide",
    )

    st.title("Pristatymų maršrutų optimizavimas")
    st.caption(
        "Maršrutas pradedamas ir baigiamas sandėlyje "
        f"(`{WAREHOUSE_KEY}`), naudojamas artimiausio kaimyno algoritmas su "
        "2-opt pagerinimu ir keliais atsitiktiniais paleidimais. Kelionės "
        "laikų matrica yra viena bendra visiems klientams, o užsakymai – tik "
        "to kliento."
    )

    clients = available_clients(str(DATA_ROOT))
    if not clients:
        st.error(f"Nerasta nė vieno kliento kataloge `{DATA_ROOT}`.")
        st.stop()

    root = str(DATA_ROOT)
    state = st.session_state

    with st.sidebar:
        st.header("Nustatymai")
        client_id = st.selectbox("Klientas", clients)
        unload_minutes = st.number_input(
            "Iškrovimo trukmė (min / užsakymas)",
            min_value=0,
            max_value=120,
            value=5,
            step=1,
        )
        st.divider()
        st.subheader("Užsakymai")
        total_library = library_size(root)
        st.caption(f"Bibliotekoje yra {total_library} užsakymų.")
        order_count = st.number_input(
            "Užsakymų skaičius generavimui",
            min_value=1,
            max_value=max(1, total_library),
            value=min(12, max(1, total_library)),
            step=1,
            help="Kiek atsitiktinių užsakymų imti iš bibliotekos.",
        )
        generate_orders = st.button(
            "🎲 Generuoti naujus užsakymus",
            help="Kiekvienas paspaudimas duoda naują atsitiktinę užsakymų imtį.",
        )
        sample_orders = st.button("Pavyzdiniai užsakymai (CSV)")
        st.divider()
        show_details = st.checkbox("Rodyti maršruto detales", value=True)

    service = RoutingService(unload_minutes=int(unload_minutes))

    # --- Užsakymai: pavyzdiniai arba generuoti iš bibliotekos --------------
    if state.get("uzsakymu_klientas") != client_id:
        state["uzsakymu_klientas"] = client_id
        state[ORDERS] = ClientScopedRepository(client_id, DATA_ROOT).load_orders()
        state["uzsakymu_sekla"] = None
        state[HISTORY] = []

    if generate_orders:
        generator = OrderGenerator(OrderLibrary(DATA_ROOT))
        previous = {order.order_id for order in state.get(ORDERS, [])}
        try:
            generated = generator.generate_new(
                client_id,
                int(order_count),
                previous,
                seed=random.randrange(1, 1_000_000),
            )
        except RouteError as error:
            st.error(f"Klaida: {error}")
        else:
            state[ORDERS] = generated.orders
            state["uzsakymu_sekla"] = generated.seed

    if sample_orders:
        state[ORDERS] = ClientScopedRepository(client_id, DATA_ROOT).load_orders()
        state["uzsakymu_sekla"] = None

    orders: list[Order] = list(state.get(ORDERS) or [])
    if not orders:
        st.error(f"Klientas `{client_id}` neturi užsakymų.")
        st.stop()

    # Maršrute kiekvienas adresas aplankomas vieną kartą, todėl seka
    # sudaroma iš unikalių adresų (užsakymų tame pačiame adrese gali būti
    # keli – iškrovimas tada skaičiuojamas už kiekvieną).
    addresses = list(dict.fromkeys(order.address for order in orders))

    matrix = load_matrix(root, client_id)
    orders_key = (
        client_id,
        state.get("uzsakymu_sekla"),
        tuple(order.order_id for order in orders),
    )

    if state.get("uzsakymu_raktas") != orders_key:
        state["uzsakymu_raktas"] = orders_key
        state[INITIAL_BASE] = random_initial_route(addresses, random.Random())
        state["pradinis_redaguotas"] = None
        state["pradinis_versija"] = state.get("pradinis_versija", 0) + 1
        state["galutinis_redaguotas"] = None
        state["galutinis_versija"] = state.get("galutinis_versija", 0) + 1
        state.pop(RESULTS, None)

    st.subheader(f"Užsakymai ({len(orders)})")
    if state.get("uzsakymu_sekla") is not None:
        st.caption(
            "Užsakymai sugeneruoti atsitiktinai iš bibliotekos "
            f"({total_library} užsakymų), sėkla {state['uzsakymu_sekla']}. "
            "Generuoti galima kiek nori kartų – po kiekvieno generavimo "
            "maršrutas skaičiuojamas iš naujo."
        )
    else:
        st.caption(
            "Naudojami pavyzdiniai kliento užsakymai iš `orders.csv`. "
            "Mygtukas „🎲 Generuoti naujus užsakymus“ ima naują atsitiktinę "
            "imtį iš bibliotekos."
        )
    st.dataframe(order_rows(orders), width="stretch", hide_index=True)

    # --- Pradinis maršrutas (redaguojamas PRIEŠ generavimą) ---------------
    st.subheader("Pradinis maršrutas")
    base_sequence = tuple(state[INITIAL_BASE])
    initial_version = int(state.get("pradinis_versija", 0))
    initial_display = list(
        state.get("pradinis_redaguotas") or base_sequence[1:-1]
    )

    initial_editor = st.data_editor(
        pd.DataFrame({"Adresas": initial_display}),
        key=f"pradinis_redaktorius_{initial_version}",
        hide_index=True,
        width="stretch",
        num_rows="fixed",
    )
    stops = column_values(initial_editor, "Adresas")
    _remember("pradinis", stops, initial_display, initial_version, "pradinis_redaguotas")
    initial_sequence = stops_to_sequence(stops)

    moved = _move_controls("pradinis", initial_sequence, initial_version, base_sequence)
    if moved is not None:
        _remember(
            "pradinis",
            list(moved[1:-1]),
            stops,
            initial_version,
            "pradinis_redaguotas",
        )

    try:
        initial_sequence = service.validate_route(orders, initial_sequence)
        initial_minutes = service.route_minutes(orders, matrix, initial_sequence)
    except RouteError as error:
        st.error(f"Klaida: {error}")
        return

    st.code(format_route(initial_sequence), language=None)
    edited = list(initial_sequence) != list(base_sequence)
    st.info(
        f"Pradinio maršruto trukmė: {initial_minutes} min. "
        + (
            "Pradinė seka pakeista rankiniu būdu."
            if edited
            else "Pradinė seka sugeneruota atsitiktinai."
        )
    )

    # --- Generavimas ------------------------------------------------------
    result = state.get(RESULTS)
    primary_column, regenerate_column = st.columns(2)
    if primary_column.button("Optimizuoti maršrutą", type="primary", key="generuoti"):
        generated_route = generate_route(
            service, client_id, orders, matrix, initial_sequence
        )
        state[RESULTS] = generated_route
        state[HISTORY] = remember_route(list(state.get(HISTORY) or []), generated_route)
        state["galutinis_redaguotas"] = None
        state["galutinis_versija"] = int(state.get("galutinis_versija", 0)) + 1
        st.rerun()

    if result and regenerate_column.button("🎲 Generuoti iš naujo", key="generuoti_is_naujo"):
        state[INITIAL_BASE] = random_initial_route(addresses, random.Random())
        state["pradinis_redaguotas"] = None
        state["pradinis_versija"] = initial_version + 1
        state["galutinis_redaguotas"] = None
        state["galutinis_versija"] = int(state.get("galutinis_versija", 0)) + 1
        base = tuple(state[INITIAL_BASE])
        generated_route = generate_route(
            service,
            client_id,
            orders,
            matrix,
            base,
            avoid_sequence=tuple(result["algorithm_sequence"]),
        )
        state[RESULTS] = generated_route
        state[HISTORY] = remember_route(list(state.get(HISTORY) or []), generated_route)
        st.rerun()

    # --- Rezultatas -------------------------------------------------------
    result = state.get(RESULTS)
    if not result:
        return

    if tuple(result["initial_sequence"]) != tuple(initial_sequence):
        st.info(
            "Pradinė seka arba užsakymai pasikeitė – generuokite maršrutą iš naujo."
        )
        return

    if int(result["unload_minutes"]) != int(unload_minutes):
        st.info(
            "Iškrovimo trukmė pasikeitė – generuokite maršrutą iš naujo."
        )
        return

    algorithm_sequence = tuple(result["algorithm_sequence"])
    algorithm_minutes = int(result["algorithm_minutes"])
    result_initial_minutes = int(result["initial_minutes"])

    st.subheader("Rezultatas")
    first, second = st.columns(2)
    first.metric("Pradinis maršrutas", f"{result_initial_minutes} min")
    second.metric("Optimizuotas maršrutas", f"{algorithm_minutes} min")
    st.caption(
        f"Generavimo sėkla: {result['seed']}. Maršrutas generuojamas iš naujo "
        "kiekvieną kartą – tą pačią sėklą įvedus pakartotinai, rezultatas "
        "atkuriamas."
    )

    if result["improved"]:
        st.success("Maršrutas pagerintas, palyginti su pradine seka.")
    else:
        st.info(
            "Atsitiktinis generavimas ne geresnis už pradinę seką, todėl "
            "grąžinta pradinė seka."
        )

    st.markdown("**Algoritmo maršrutas**")
    st.code(format_route(algorithm_sequence), language=None)

    if show_details:
        st.markdown("**Pradinė seka**")
        st.code(format_route(tuple(result["initial_sequence"])), language=None)

    # --- Galutinė seka (redaguojama PO generavimo) ------------------------
    st.markdown("**Galutinis maršrutas (redaguojamas)**")
    final_version = int(state.get("galutinis_versija", 0))
    final_display = list(
        state.get("galutinis_redaguotas") or algorithm_sequence[1:-1]
    )
    final_editor = st.data_editor(
        pd.DataFrame({"Adresas": final_display}),
        key=f"galutinis_redaktorius_{final_version}",
        hide_index=True,
        width="stretch",
        num_rows="fixed",
    )
    final_stops = column_values(final_editor, "Adresas")
    _remember(
        "galutinis", final_stops, final_display, final_version, "galutinis_redaguotas"
    )
    final_sequence = stops_to_sequence(final_stops)

    final_moved = _move_controls(
        "galutinis", final_sequence, final_version, algorithm_sequence
    )
    if final_moved is not None:
        _remember(
            "galutinis",
            list(final_moved[1:-1]),
            final_stops,
            final_version,
            "galutinis_redaguotas",
        )

    try:
        final_route = service.manual_route(
            orders,
            matrix,
            final_sequence,
            initial_sequence=tuple(result["initial_sequence"]),
            client_id=client_id,
        )
    except RouteError as error:
        st.error(f"Klaida: {error}")
        return

    final_sequence = final_route.sequence
    final_minutes = final_route.total_minutes

    final_column, diff_column = st.columns(2)
    final_column.metric("Galutinis maršrutas", f"{final_minutes} min")
    diff_column.metric(
        "Skirtumas nuo algoritmo",
        f"{final_minutes - algorithm_minutes:+d} min",
        help=(
            "Lyginama su algoritmo maršrutu, o ne su pradine seka. 0 min reiškia, "
            "kad galutinė seka dar nekeista. Pakeiskite eilutes lentelėje arba "
            "pasirinkite stotelę ir spauskite Aukštyn / Žemyn – skirtumas "
            "perskaičiuojamas iš karto."
        ),
    )

    if final_minutes == algorithm_minutes:
        st.caption(
            "Galutinis maršrutas nekeistas – jis sutampa su algoritmo maršrutu."
        )

    notice = manual_edit_notice(
        algorithm_minutes, final_minutes, result_initial_minutes
    )
    if notice is not None:
        level, text = notice
        (st.success if level == "success" else st.warning)(text)

    st.code(format_route(final_sequence), language=None)

    if show_details:
        st.markdown("**Stotelės (kelionė + iškrovimas = kaupiamasis laikas)**")
        st.dataframe(
            route_stop_rows(
                final_sequence,
                service.breakdown(orders, matrix, final_sequence),
                orders,
            ),
            width="stretch",
            hide_index=True,
        )

    # --- Maršrutų peržiūra: paskutiniai generavimai ------------------------
    history = list(state.get(HISTORY) or [])
    if history:
        st.subheader("Maršrutų peržiūra")
        st.caption(
            f"Paskutiniai {len(history)} generavimai (naujausias viršuje). "
            "Kiekvieną maršrutą galima atkartoti įvedus jo sėklą."
        )
        st.dataframe(history, width="stretch", hide_index=True)


if __name__ == "__main__":
    main()
