"""Streamlit sąsaja, kuri dirba tik per API.

Verslo logikos čia nėra: užsakymai, maršrutai ir nustatymai gaunami bei
saugomi serveryje (`src/kursinis/api/`), o šis failas tik rodo duomenis ir
siunčia naudotojo veiksmus. Todėl ta pati taisyklė galioja ir CLI, ir API, ir
sąsajai.
"""

from __future__ import annotations

import random
import sys
from pathlib import Path
from typing import Any

import pandas as pd
import streamlit as st

SRC = Path(__file__).resolve().parents[2]
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from kursinis.domain.models import WAREHOUSE_KEY, Order, RouteStep
from kursinis.domain.optimizer import move_stop, random_initial_route
from kursinis.web.api_client import ApiClient, ApiError, Session

SESSION = "sesija"
RESULTS = "rezultatas"
ORDERS = "uzsakymai"
HISTORY = "istorija"
INITIAL_BASE = "pradinis_atsitiktinis"
SETTINGS = "nustatymai"
EVALUATIONS = "ivertinimai"

HISTORY_LIMIT = 20
EVALUATION_CACHE_LIMIT = 64


def format_route(sequence: tuple[str, ...]) -> str:
    return " -> ".join(sequence)


def route_stop_rows(
    sequence: tuple[str, ...],
    steps: list[RouteStep] | None = None,
    orders: list[Order] | None = None,
) -> list[dict[str, object]]:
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
    initial_minutes = int(result["initial_minutes"])
    algorithm_minutes = int(result["algorithm_minutes"])
    return {
        "Nr.": number,
        "Sėkla": result["seed"],
        "Užsakymų": result["orders"],
        "Pradinis (min)": initial_minutes,
        "Optimizuotas (min)": algorithm_minutes,
        "Sutaupyta (min)": initial_minutes - algorithm_minutes,
        "Pagerintas": "taip" if result["improved"] else "ne",
        "Maršrutas serveryje": result.get("route_id"),
    }


def remember_route(
    history: list[dict[str, object]],
    result: dict[str, object],
) -> list[dict[str, object]]:
    number = max((int(row["Nr."]) for row in history), default=0) + 1
    updated = [history_row(number, result), *history]
    return updated[:HISTORY_LIMIT]


def order_rows(orders: list[Order]) -> list[dict[str, object]]:
    return [
        {
            "Užsakymo Nr.": order.order_id,
            "Adresas": order.address,
            "Klientas": order.client_id,
        }
        for order in orders
    ]


def stops_to_sequence(stops: list[str]) -> tuple[str, ...]:
    cleaned = [str(stop).strip() for stop in stops]
    return (WAREHOUSE_KEY, *[stop for stop in cleaned if stop], WAREHOUSE_KEY)


def column_values(table: object, column: str) -> list[str]:
    if hasattr(table, "columns"):
        return [str(value) for value in table[column].tolist()]
    return [str(row[column]) for row in table]


def manual_edit_notice(
    algorithm_minutes: int,
    manual_minutes: int,
    initial_minutes: int,
) -> tuple[str, str] | None:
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


def orders_from_api(payload: list[dict[str, Any]]) -> list[Order]:
    return [
        Order(
            order_id=str(item["order_id"]),
            address=str(item["address"]),
            client_id=str(item["client_id"]),
        )
        for item in payload
    ]


def steps_from_api(payload: list[dict[str, Any]]) -> list[RouteStep]:
    return [
        RouteStep(
            index=int(item["index"]),
            address=str(item["address"]),
            travel_minutes=int(item["travel_minutes"]),
            unload_minutes=int(item["unload_minutes"]),
            total_minutes=int(item["total_minutes"]),
        )
        for item in payload
    ]


def evaluate_sequence(
    client: ApiClient,
    sequence: tuple[str, ...],
    unload_minutes: int,
) -> tuple[int, list[RouteStep]]:
    """Įvertina seką serveriu, rezultatą trumpam įsimena sesijoje."""

    cache: dict[tuple[tuple[str, ...], int], tuple[int, list[RouteStep]]] = (
        st.session_state.setdefault(EVALUATIONS, {})
    )
    key = (tuple(sequence), int(unload_minutes))
    if key in cache:
        return cache[key]

    body = client.evaluate_route(list(sequence))
    result = (int(body["total_minutes"]), steps_from_api(body["steps"]))
    if len(cache) >= EVALUATION_CACHE_LIMIT:
        cache.clear()
    cache[key] = result
    return result


def _move_controls(
    prefix: str,
    sequence: tuple[str, ...],
    version: int,
    reset_sequence: tuple[str, ...],
) -> tuple[str, ...] | None:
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
    if list(stops) == list(previous):
        return

    st.session_state[state_key] = list(stops)
    st.session_state[f"{prefix}_versija"] = version + 1
    st.rerun()


def _fail(error: ApiError) -> None:
    """Jei žetonas nebegalioja – grąžina į prisijungimą, kitaip rodo klaidą."""

    if error.is_auth_error:
        st.session_state.pop(SESSION, None)
        _reset_client_state()
        st.warning("Prisijungimo galiojimas baigėsi – prisijunkite iš naujo.")
        st.rerun()
    st.error(f"Klaida: {error}")


def _login_form(client: ApiClient) -> None:
    with st.form("prisijungimas"):
        st.markdown("**Prisijungimas**")
        email = st.text_input("El. paštas", value="dispatcher@client_a.lt")
        password = st.text_input("Slaptažodis", type="password")
        submitted = st.form_submit_button("Prisijungti", type="primary")

    if not submitted:
        st.caption(
            "Duomenys imami iš API. Jei serveris nepaleistas, terminale įvykdykite "
            "`uv run kursinis-api`."
        )
        return

    try:
        session = client.login(email, password)
    except ApiError as error:
        st.error(f"Klaida: {error}")
        return

    st.session_state[SESSION] = session
    _reset_client_state()
    st.rerun()


def _reset_client_state() -> None:
    for key in (RESULTS, ORDERS, HISTORY, INITIAL_BASE, SETTINGS, EVALUATIONS):
        st.session_state.pop(key, None)
    for key in ("uzsakymu_raktas", "pradinis_versija", "galutinis_versija"):
        st.session_state.pop(key, None)
    st.session_state["pradinis_redaguotas"] = None
    st.session_state["galutinis_redaguotas"] = None


def _sidebar(client: ApiClient, session: Session) -> dict[str, Any]:
    state = st.session_state
    with st.sidebar:
        st.header("Prisijungimas")
        st.caption(
            f"**{session.email}**\n\n"
            f"Klientas: `{session.client_id}`\n\n"
            f"Rolė: `{session.role}`"
        )
        if st.button("Atsijungti"):
            st.session_state.pop(SESSION, None)
            _reset_client_state()
            st.rerun()

        st.divider()
        st.subheader("Kliento nustatymai")
        try:
            settings = client.settings()
        except ApiError as error:
            _fail(error)
            st.stop()
        state[SETTINGS] = settings

        can_configure = session.can_configure
        unload_minutes = st.number_input(
            "Iškrovimo trukmė (min / užsakymas)",
            min_value=0,
            max_value=120,
            value=int(settings["unload_minutes"]),
            step=1,
            disabled=not can_configure,
            key=f"unload_{settings['unload_minutes']}",
        )
        order_count = st.number_input(
            "Užsakymų skaičius generavimui",
            min_value=1,
            max_value=500,
            value=int(settings["default_order_count"]),
            step=1,
            disabled=not can_configure,
            key=f"count_{settings['default_order_count']}",
        )

        if can_configure and (
            int(unload_minutes) != int(settings["unload_minutes"])
            or int(order_count) != int(settings["default_order_count"])
        ):
            if st.button("Išsaugoti nustatymus"):
                try:
                    client.update_settings(
                        unload_minutes=int(unload_minutes),
                        default_order_count=int(order_count),
                    )
                except ApiError as error:
                    st.error(f"Klaida: {error}")
                else:
                    st.session_state.pop(EVALUATIONS, None)
                    st.rerun()
        elif not can_configure:
            st.caption(
                "Rolė `courier` maršrutus generuoja ir koreguoja pati, o kliento "
                "nustatymus ir užsakymų imtį tvarko `dispatcher`."
            )

        st.divider()
        st.subheader("Užsakymai")
        generate_orders = st.button(
            "Generuoti naujus užsakymus",
            disabled=not can_configure,
            help="Kiekvienas paspaudimas duoda naują atsitiktinę užsakymų imtį.",
        )
        sample_orders = st.button(
            "Pavyzdiniai užsakymai (CSV)",
            disabled=not can_configure,
        )
        st.divider()
        show_details = st.checkbox("Rodyti maršruto detales", value=True)

    return {
        "unload_minutes": int(unload_minutes),
        "order_count": int(order_count),
        "generate_orders": generate_orders,
        "sample_orders": sample_orders,
        "show_details": show_details,
    }


def _load_orders(
    client: ApiClient,
    session: Session,
    controls: dict[str, Any],
) -> list[Order]:
    state = st.session_state
    error: ApiError | None = None

    if controls["generate_orders"]:
        try:
            payload = client.generate_orders(int(controls["order_count"]))
        except ApiError as failure:
            error = failure
        else:
            state[ORDERS] = orders_from_api(payload)
            state.pop(RESULTS, None)

    if controls["sample_orders"]:
        try:
            payload = client.sample_orders()
        except ApiError as failure:
            error = failure
        else:
            state[ORDERS] = orders_from_api(payload)
            state.pop(RESULTS, None)

    if error is not None:
        _fail(error)

    if ORDERS not in state:
        try:
            state[ORDERS] = orders_from_api(client.orders())
        except ApiError as failure:
            _fail(failure)
            st.stop()

    return list(state[ORDERS])


def _ensure_initial_base(orders: list[Order]) -> tuple[str, ...]:
    state = st.session_state
    addresses = list(dict.fromkeys(order.address for order in orders))
    orders_key = (tuple(order.order_id for order in orders), tuple(addresses))

    if state.get("uzsakymu_raktas") != orders_key:
        state["uzsakymu_raktas"] = orders_key
        state[INITIAL_BASE] = random_initial_route(addresses, random.Random())
        state["pradinis_redaguotas"] = None
        state["pradinis_versija"] = int(state.get("pradinis_versija", 0)) + 1
        state["galutinis_redaguotas"] = None
        state["galutinis_versija"] = int(state.get("galutinis_versija", 0)) + 1
        state.pop(RESULTS, None)

    return tuple(state[INITIAL_BASE])


def _initial_route_section(
    base_sequence: tuple[str, ...],
    unload_minutes: int,
    client: ApiClient,
) -> tuple[str, ...] | None:
    state = st.session_state
    st.subheader("Pradinis maršrutas")
    version = int(state.get("pradinis_versija", 0))
    display = list(state.get("pradinis_redaguotas") or base_sequence[1:-1])

    editor = st.data_editor(
        pd.DataFrame({"Adresas": display}),
        key=f"pradinis_redaktorius_{version}",
        hide_index=True,
        width="stretch",
        num_rows="fixed",
    )
    stops = column_values(editor, "Adresas")
    _remember("pradinis", stops, display, version, "pradinis_redaguotas")
    sequence = stops_to_sequence(stops)

    moved = _move_controls("pradinis", sequence, version, base_sequence)
    if moved is not None:
        _remember(
            "pradinis", list(moved[1:-1]), stops, version, "pradinis_redaguotas"
        )

    try:
        minutes, _ = evaluate_sequence(client, sequence, unload_minutes)
    except ApiError as error:
        st.error(f"Klaida: {error}")
        return None

    st.code(format_route(sequence), language=None)
    edited = list(sequence) != list(base_sequence)
    st.info(
        f"Pradinio maršruto trukmė: {minutes} min. "
        + (
            "Pradinė seka pakeista rankiniu būdu."
            if edited
            else "Pradinė seka sugeneruota atsitiktinai."
        )
    )
    return sequence


def _generate(
    client: ApiClient,
    session: Session,
    orders: list[Order],
    sequence: tuple[str, ...],
    unload_minutes: int,
    *,
    avoid_sequence: tuple[str, ...] | None = None,
) -> None:
    state = st.session_state
    initial_minutes, _ = evaluate_sequence(client, sequence, unload_minutes)
    seed = random.randrange(1, 1_000_000)
    try:
        route = client.create_route(
            initial_sequence=list(sequence),
            avoid_sequence=list(avoid_sequence) if avoid_sequence else None,
            seed=seed,
        )
    except ApiError as error:
        st.error(f"Klaida: {error}")
        return

    result = {
        "route_id": route["route_id"],
        "seed": route["seed"] if route.get("seed") is not None else seed,
        "client_id": session.client_id,
        "orders": len(orders),
        "initial_sequence": tuple(sequence),
        "initial_minutes": initial_minutes,
        "algorithm_sequence": tuple(route["sequence"]),
        "algorithm_minutes": int(route["total_minutes"]),
        "algorithm_steps": steps_from_api(route["steps"]),
        "improved": bool(route["improved"]),
        "unload_minutes": unload_minutes,
    }
    state[RESULTS] = result
    state[HISTORY] = remember_route(list(state.get(HISTORY) or []), result)
    state["galutinis_redaguotas"] = None
    state["galutinis_versija"] = int(state.get("galutinis_versija", 0)) + 1
    st.rerun()


def _result_section(
    client: ApiClient,
    session: Session,
    orders: list[Order],
    initial_sequence: tuple[str, ...],
    unload_minutes: int,
    show_details: bool,
) -> None:
    state = st.session_state
    result = state.get(RESULTS)
    if not result:
        return

    if tuple(result["initial_sequence"]) != tuple(initial_sequence):
        st.info("Pradinė seka arba užsakymai pasikeitė – generuokite maršrutą iš naujo.")
        return
    if int(result["unload_minutes"]) != int(unload_minutes):
        st.info("Iškrovimo trukmė pasikeitė – generuokite maršrutą iš naujo.")
        return

    algorithm_sequence = tuple(result["algorithm_sequence"])
    algorithm_minutes = int(result["algorithm_minutes"])
    initial_minutes = int(result["initial_minutes"])

    st.subheader("Rezultatas")
    first, second = st.columns(2)
    first.metric("Pradinis maršrutas", f"{initial_minutes} min")
    second.metric("Optimizuotas maršrutas", f"{algorithm_minutes} min")
    st.caption(
        f"Generavimo sėkla: {result['seed']}. Maršrutas serveryje įrašytas kaip "
        f"Nr. {result['route_id']}."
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

    st.markdown("**Galutinis maršrutas (redaguojamas)**")
    version = int(state.get("galutinis_versija", 0))
    display = list(state.get("galutinis_redaguotas") or algorithm_sequence[1:-1])
    editor = st.data_editor(
        pd.DataFrame({"Adresas": display}),
        key=f"galutinis_redaktorius_{version}",
        hide_index=True,
        width="stretch",
        num_rows="fixed",
    )
    stops = column_values(editor, "Adresas")
    _remember("galutinis", stops, display, version, "galutinis_redaguotas")
    final_sequence = stops_to_sequence(stops)

    moved = _move_controls("galutinis", final_sequence, version, algorithm_sequence)
    if moved is not None:
        _remember(
            "galutinis", list(moved[1:-1]), stops, version, "galutinis_redaguotas"
        )

    try:
        final_minutes, final_steps = evaluate_sequence(
            client, final_sequence, unload_minutes
        )
    except ApiError as error:
        st.error(f"Klaida: {error}")
        return

    final_column, diff_column = st.columns(2)
    final_column.metric("Galutinis maršrutas", f"{final_minutes} min")
    diff_column.metric(
        "Skirtumas nuo algoritmo",
        f"{final_minutes - algorithm_minutes:+d} min",
        help=(
            "Lyginama su algoritmo maršrutu, o ne su pradine seka. 0 min reiškia, "
            "kad galutinė seka dar nekeista."
        ),
    )

    if final_minutes == algorithm_minutes:
        st.caption("Galutinis maršrutas nekeistas – jis sutampa su algoritmo maršrutu.")

    notice = manual_edit_notice(algorithm_minutes, final_minutes, initial_minutes)
    if notice is not None:
        level, text = notice
        (st.success if level == "success" else st.warning)(text)

    st.code(format_route(final_sequence), language=None)

    save, _ = st.columns(2)
    if (
        final_sequence != algorithm_sequence
        and save.button("Išsaugoti koregavimą serveryje", key="issaugoti_koregavima")
    ):
        try:
            client.edit_route(int(result["route_id"]), list(final_sequence))
        except ApiError as error:
            _fail(error)
        else:
            st.success(f"Maršrutas Nr. {result['route_id']} atnaujintas serveryje.")

    if show_details:
        st.markdown("**Stotelės (kelionė + iškrovimas = kaupiamasis laikas)**")
        st.dataframe(
            route_stop_rows(final_sequence, final_steps, orders),
            width="stretch",
            hide_index=True,
        )


def _server_history(client: ApiClient) -> None:
    try:
        records = client.routes()
    except ApiError as error:
        st.warning(f"Maršrutų istorijos gauti nepavyko: {error}")
        return

    history = list(st.session_state.get(HISTORY) or [])
    if history:
        st.subheader("Maršrutų peržiūra")
        st.caption(
            f"Paskutiniai {len(history)} generavimai šioje sesijoje (naujausias "
            "viršuje). Visi jie įrašyti ir serveryje."
        )
        st.dataframe(history, width="stretch", hide_index=True)

    if records:
        with st.expander(f"Serveryje įrašyti maršrutai ({len(records)})"):
            st.dataframe(
                [
                    {
                        "Nr.": record["route_id"],
                        "Užsakymų": len(record["sequence"]) - 2,
                        "Trukmė (min)": record["total_minutes"],
                        "Pagerintas": "taip" if record["improved"] else "ne",
                        "Sėkla": record["seed"],
                        "Kas": record["created_by"],
                        "Kada": record["created_at"],
                    }
                    for record in records
                ],
                width="stretch",
                hide_index=True,
            )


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
        "2-opt pagerinimu ir keliais atsitiktiniais paleidimais. Sąsaja dirba "
        "per API: klientą ir jo duomenis nustato prisijungęs naudotojas."
    )

    client = ApiClient()
    session: Session | None = st.session_state.get(SESSION)

    if session is None:
        _login_form(client)
        st.info(
            "Prisijunkite, kad matytumėte savo kliento užsakymus. "
            "Demonstraciniai naudotojai: `dispatcher@client_a.lt` ir "
            "`kurjeris@client_a.lt` (slaptažodis `slaptazodis123`)."
        )
        return

    client = client.with_token(session.token)
    controls = _sidebar(client, session)

    orders = _load_orders(client, session, controls)
    if not orders:
        st.error(f"Klientas `{session.client_id}` neturi užsakymų.")
        st.stop()

    base_sequence = _ensure_initial_base(orders)

    st.subheader(f"Užsakymai ({len(orders)})")
    st.caption(
        "Užsakymai saugomi serveryje. Mygtukas „Generuoti naujus užsakymus“ ima "
        "naują atsitiktinę imtį iš bibliotekos, o „Pavyzdiniai užsakymai (CSV)“ "
        "grąžina pradinius kliento užsakymus."
    )
    st.dataframe(order_rows(orders), width="stretch", hide_index=True)

    initial_sequence = _initial_route_section(
        base_sequence, controls["unload_minutes"], client
    )
    if initial_sequence is None:
        return

    result = st.session_state.get(RESULTS)
    primary_column, regenerate_column = st.columns(2)
    if primary_column.button(
        "Optimizuoti maršrutą",
        type="primary",
        key="generuoti",
    ):
        _generate(
            client,
            session,
            orders,
            initial_sequence,
            controls["unload_minutes"],
        )

    if result and regenerate_column.button(
        "Generuoti iš naujo",
        key="generuoti_is_naujo",
    ):
        addresses = list(dict.fromkeys(order.address for order in orders))
        st.session_state[INITIAL_BASE] = random_initial_route(addresses, random.Random())
        st.session_state["pradinis_redaguotas"] = None
        st.session_state["pradinis_versija"] = (
            int(st.session_state.get("pradinis_versija", 0)) + 1
        )
        _generate(
            client,
            session,
            orders,
            tuple(st.session_state[INITIAL_BASE]),
            controls["unload_minutes"],
            avoid_sequence=tuple(result["algorithm_sequence"]),
        )

    if not session.can_configure:
        st.caption(
            "Rolė `courier` generuoja ir koreguoja savo maršrutą, o kliento "
            "nustatymus bei užsakymų imtį keičia tik `dispatcher`."
        )

    _result_section(
        client,
        session,
        orders,
        initial_sequence,
        controls["unload_minutes"],
        controls["show_details"],
    )

    _server_history(client)


if __name__ == "__main__":
    main()
