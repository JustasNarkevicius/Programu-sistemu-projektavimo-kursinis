"""Streamlit sąsajos pagalbinių funkcijų testai.

Sąsaja neturi savo verslo logikos, todėl tikrinami tik tie elementai,
kuriuos ji prideda: formavimas ir klientų sąrašas. Pati Streamlit aplikacija
paleidžiama rankiniu būdu.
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


def test_format_route_uses_arrow(web_app):
    """Maršrutas atvaizduojamas ta pačia forma kaip CLI."""
    assert web_app.format_route(("S", "A", "B", "S")) == "S -> A -> B -> S"


def test_stop_rows_mark_warehouse(web_app):
    """Sandėlis pažymimas atskirai nuo pristatymo taškų."""
    rows = web_app.route_stop_rows(("S", "A", "B", "S"))

    assert [row["Tipas"] for row in rows] == [
        "Sandėlis",
        "Pristatymas",
        "Pristatymas",
        "Sandėlis",
    ]
    assert [row["Nr."] for row in rows] == [1, 2, 3, 4]


def test_available_clients_lists_sample_data(web_app):
    """Sąsajoje matomi abu pavyzdiniai klientai."""
    assert web_app.available_clients(str(DATA_ROOT)) == ["client_a", "client_b"]


def test_available_clients_handles_missing_directory(web_app):
    """Nerastas katalogas grąžina tuščią sąrašą, o ne klaidą."""
    assert web_app.available_clients(str(DATA_ROOT / "nera")) == []
