from __future__ import annotations

from pathlib import Path

import pytest

APP_PATH = Path(__file__).resolve().parents[1] / "src" / "kursinis" / "web" / "app.py"

# Streamlit `AppTest` numatytasis limitas yra 3 s, o vien paleidimas (streamlit +
# pandas importas pačioje scenarijuje) trunka apie 2 s, tad lėtesnėje mašinoje
# testas nukristų dėl `RuntimeError: AppTest script run timed out`. Todėl laikas
# duodamas su atsarga: scenarijus turi įveikti importą, o ne laukti tinklo.
RUN_TIMEOUT_SECONDS = 30


@pytest.fixture(scope="module")
def app_test():
    streamlit_testing = pytest.importorskip("streamlit.testing.v1")
    return streamlit_testing


def paleisti_sasaja(app_test):
    at = app_test.AppTest.from_file(str(APP_PATH))
    at.run(timeout=RUN_TIMEOUT_SECONDS)
    return at


def test_sasaja_paleidziasi_ir_rodo_prisijungima(app_test):
    at = paleisti_sasaja(app_test)

    assert not at.exception
    assert "Pristatymų maršrutų optimizavimas" in at.title[0].value
    assert len(at.text_input) == 2
    assert at.text_input[0].value == "dispatcher@client_a.lt"
    assert at.button[0].label == "Prisijungti"


def test_be_prisijungimo_marstrutu_nerodo(app_test):
    at = paleisti_sasaja(app_test)

    assert not at.exception
    assert not at.dataframe
    assert any("Prisijunkite" in info.value for info in at.info)
