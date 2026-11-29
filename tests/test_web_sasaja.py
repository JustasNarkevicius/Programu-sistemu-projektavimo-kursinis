"""Streamlit sąsajos pagalbinių funkcijų testai.

Sąsaja neturi savo verslo logikos, todėl tikrinami tik tie elementai,
kuriuos ji prideda: maršruto formavimas, stotelių lentelė ir klientų sąrašas.
Pati Streamlit aplikacija paleidžiama rankiniu būdu.
"""

from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest

APP_PATH = Path(__file__).resolve().parents[1] / "src" / "kursinis" / "web" / "app.py"
DATA_ROOT = Path(__file__).resolve().parents[1] / "data"


@pytest.fixture(scope="module")
def web_app():
    pytest.importorskip("streamlit")
    spec = importlib.util.spec_from_file_location("kursinis_web_app", APP_PATH)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_format_route_rodo_marstruta_su_rodykle(web_app):
    """Maršrutas atvaizduojamas ta pačia forma kaip CLI."""
    assert web_app.format_route(("S", "A", "B", "S")) == "S -> A -> B -> S"


def _order(order_id: str, address: str):
    from kursinis.domain.models import Order

    return Order(order_id=order_id, address=address, client_id="client_a")


def test_stoteliu_lentele_su_suskaidymu_rodo_laikus(web_app):
    """Perdavus suskaidymą, lentelė rodo kelionę, iškrovimą ir laiką iš viso."""
    from kursinis.domain.models import DistanceMatrix, RouteStep

    matrix = DistanceMatrix()
    matrix.add("S", "A", 10)
    matrix.add("A", "B", 5)
    matrix.add("B", "S", 15)
    steps = [
        RouteStep(1, "A", 10, 5, 15),
        RouteStep(2, "B", 5, 10, 30),
        RouteStep(3, "S", 15, 0, 45),
    ]
    orders = [_order("1", "A"), _order("2", "B"), _order("3", "B")]

    rows = web_app.route_stop_rows(("S", "A", "B", "S"), steps, orders)

    assert [row["Nr."] for row in rows] == [1, 2, 3, 4]
    assert [row["Užsakymai"] for row in rows] == [0, 1, 2, 0]
    assert [row["Kelionė (min)"] for row in rows] == [0, 10, 5, 15]
    assert [row["Iškrovimas (min)"] for row in rows] == [0, 5, 10, 0]
    assert [row["Iš viso (min)"] for row in rows] == [0, 15, 30, 45]


def test_marstrutu_perziura_rodo_naujausia_irasa_pirmiau(web_app):
    """Istorijos sąraše naujausias generavimas – pirmas, o sąrašas ribojamas."""
    result = {
        "seed": 42,
        "orders": 12,
        "initial_sequence": ("S", "A", "B", "S"),
        "initial_minutes": 100,
        "algorithm_sequence": ("S", "A", "B", "S"),
        "algorithm_minutes": 70,
        "improved": True,
        "unload_minutes": 5,
    }

    history = web_app.remember_route([], result)
    history = web_app.remember_route(history, result)

    assert [row["Nr."] for row in history] == [2, 1]
    assert history[0]["Sutaupyta (min)"] == 30
    assert history[0]["Pagerintas"] == "taip"
    assert history[0]["Sėkla"] == 42
    assert history[0]["Užsakymų"] == 12
    assert len(history) == 2
