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

from kursinis.application.uzsakymu_generatorius import DEFAULT_COUNT, OrderGenerator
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


def test_visi_bibliotekos_adresai_yra_bendroje_matricoje(library: OrderLibrary, matrix):
    """Bibliotekoje nėra adresų, kurių matrica nežinotų (kitaip maršrutas lūžtų)."""
    unknown = sorted(address for address in library.addresses() if not matrix.has(address))

    assert unknown == []


# --- Generavimas ---------------------------------------------------------


@pytest.mark.parametrize("count", [1, DEFAULT_COUNT, 40])
def test_generavimas_grazina_prasytu_uzsakymu_skaiciu(generator, count):
    """Sugeneruojama lygiai tiek užsakymų, kiek paprašyta (be pakartojimų)."""
    generated = generator.generate("client_a", count)

    assert len(generated.orders) == count
    assert len(set(ids(generated.orders))) == count


# --- Nauja imtis kiekvieną generavimą ------------------------------------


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
