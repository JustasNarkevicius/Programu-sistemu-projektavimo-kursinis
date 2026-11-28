"""Streamlit sąsaja.

Sąsaja tik surenka įvestį ir parodo rezultatą – visos verslo taisyklės
lieka :mod:`kursinis.application.marsruto_servisas` ir
:mod:`kursinis.domain` sluoksniuose.

Paleidimas::

    uv run streamlit run src/kursinis/web/app.py
"""

from __future__ import annotations

import sys
from pathlib import Path

import streamlit as st

# Leidžia paleisti ``streamlit run src/kursinis/web/app.py`` be įdiegto paketo.
SRC = Path(__file__).resolve().parents[2]
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from kursinis.application.marsruto_servisas import RoutingService  # noqa: E402
from kursinis.domain.errors import RouteError  # noqa: E402
from kursinis.domain.models import Route, WAREHOUSE_KEY  # noqa: E402
from kursinis.infrastructure.kliento_duomenys import (  # noqa: E402
    ClientScopedRepository,
)

DATA_ROOT = Path(__file__).resolve().parents[3] / "data"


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


def format_route(sequence: tuple[str, ...]) -> str:
    return " -> ".join(sequence)


def route_stop_rows(sequence: tuple[str, ...]) -> list[dict[str, object]]:
    """Stotelių lentelė; sandėlis žymimas atskirai."""
    rows: list[dict[str, object]] = []
    for index, stop in enumerate(sequence):
        rows.append(
            {
                "Nr.": index + 1,
                "Taškas": stop,
                "Tipas": "Sandėlis" if stop == WAREHOUSE_KEY else "Pristatymas",
            }
        )
    return rows


def show_result(
    route: Route,
    initial_sequence: tuple[str, ...],
    initial_minutes: int,
    show_details: bool,
) -> None:
    saved = initial_minutes - route.total_minutes

    first, second, third = st.columns(3)
    first.metric("Pradinis maršrutas", f"{initial_minutes} min")
    second.metric(
        "Optimizuotas maršrutas",
        f"{route.total_minutes} min",
        delta=f"-{saved} min" if saved else None,
        delta_color="normal" if saved else "off",
    )
    third.metric("Sutaupyta", f"{saved} min")

    if route.improved:
        st.success("Maršrutas pagerintas.")
    else:
        st.info(
            "Artimiausio kaimyno maršrutas ne geresnis už pradinį, "
            "todėl grąžintas pradinis maršrutas."
        )

    st.subheader("Maršrutas")
    st.code(format_route(route.sequence), language=None)

    if show_details:
        left, right = st.columns(2)
        with left:
            st.markdown("**Pradinis**")
            st.code(format_route(initial_sequence), language=None)
        with right:
            st.markdown("**Optimizuotas**")
            st.code(format_route(route.sequence), language=None)

        st.markdown("**Stotelės**")
        st.dataframe(
            route_stop_rows(route.sequence),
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
        f"(`{WAREHOUSE_KEY}`), naudojamas artimiausio kaimyno algoritmas. "
        "Kelionės laikų matrica yra viena bendra visiems klientams, "
        "o užsakymai – tik to kliento."
    )

    clients = available_clients(str(DATA_ROOT))
    if not clients:
        st.error(f"Nerasta nė vieno kliento kataloge `{DATA_ROOT}`.")
        st.stop()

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
        show_details = st.checkbox("Rodyti maršruto detales", value=True)

    repository = ClientScopedRepository(client_id, DATA_ROOT)
    orders = repository.load_orders()
    matrix = repository.load_matrix()

    st.subheader(f"Užsakymai ({len(orders)})")
    st.dataframe(
        [
            {
                "Užsakymo Nr.": order.order_id,
                "Adresas": order.address,
                "Klientas": order.client_id,
            }
            for order in orders
        ],
        width="stretch",
        hide_index=True,
    )

    initial_input = st.text_input(
        "Pradinis maršrutas (adresai per kablelį)",
        value=",".join(order.address for order in orders),
        help="Palyginimo bazė. Palikus numatytąją reikšmę naudojama "
        "užsakymų įvedimo tvarka.",
    )

    if not st.button("Optimizuoti maršrutą", type="primary"):
        return

    service = RoutingService(unload_minutes=int(unload_minutes))
    stops = [part.strip() for part in initial_input.split(",") if part.strip()]
    initial_sequence = (WAREHOUSE_KEY, *stops, WAREHOUSE_KEY)

    try:
        route = service.optimize(
            client_id=client_id,
            orders=orders,
            matrix=matrix,
            initial_sequence=initial_sequence,
        )
        initial_minutes = service.route_minutes(orders, matrix, initial_sequence)
    except RouteError as error:
        st.error(f"Klaida: {error}")
        return

    show_result(route, initial_sequence, initial_minutes, show_details)


if __name__ == "__main__":
    main()
