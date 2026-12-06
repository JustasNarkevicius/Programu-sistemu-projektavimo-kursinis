from __future__ import annotations

from collections.abc import Iterator, Sequence
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from kursinis.api.app import create_app
from kursinis.api.settings import AppSettings
from kursinis.domain.models import DistanceMatrix, Order
from kursinis.infrastructure.duomenu_baze import connect, seed_database

ETALONAS_TIMES = {
    ("S", "A"): 10,
    ("S", "B"): 15,
    ("S", "C"): 20,
    ("A", "B"): 5,
    ("A", "C"): 25,
    ("B", "C"): 10,
}

UNLOAD_MINUTES = 5


@pytest.fixture
def matrix() -> DistanceMatrix:
    m = DistanceMatrix()
    for (source, target), minutes in ETALONAS_TIMES.items():
        m.add(source, target, minutes)
    return m


@pytest.fixture
def unload() -> int:
    return UNLOAD_MINUTES


@pytest.fixture
def etalono_uzsakymai() -> list[Order]:
    return [
        Order("1", "C", "client_a"),
        Order("2", "A", "client_a"),
        Order("3", "B", "client_a"),
    ]


# --- API (III etapas) ------------------------------------------------------

DATA_ROOT = Path(__file__).resolve().parents[1] / "data"
DEMO_PASSWORD = "slaptazodis"


@pytest.fixture
def api_settings(tmp_path) -> AppSettings:
    return AppSettings(
        database_path=tmp_path / "kursinis_test.db",
        data_root=DATA_ROOT,
        jwt_secret="test-secret-test-secret-test-secret",
        token_ttl_seconds=600,
        issuer="kursinis-api-test",
        demo_password=DEMO_PASSWORD,
    )


@pytest.fixture
def api(api_settings: AppSettings) -> Iterator[TestClient]:
    connection = connect(api_settings.database_path)
    try:
        seed_database(connection, api_settings.data_root, api_settings.demo_password)
    finally:
        connection.close()

    with TestClient(create_app(api_settings)) as client:
        yield client


@pytest.fixture
def prisijungti(api: TestClient):
    def _login(email: str, password: str = DEMO_PASSWORD) -> dict[str, str]:
        response = api.post(
            "/auth/login",
            json={"email": email, "password": password},
        )
        assert response.status_code == 200, response.text
        token = response.json()["access_token"]
        return {"Authorization": f"Bearer {token}"}

    return _login


@pytest.fixture
def dispeceris_a(prisijungti) -> dict[str, str]:
    return prisijungti("dispatcher@client_a.lt")


@pytest.fixture
def dispeceris_b(prisijungti) -> dict[str, str]:
    return prisijungti("dispatcher@client_b.lt")


@pytest.fixture
def kurjeris_a(prisijungti) -> dict[str, str]:
    return prisijungti("kurjeris@client_a.lt")


def sugeneruoti_marsruta(
    api: TestClient,
    headers: dict[str, str],
    seed: int | None = 0,
    initial_sequence: Sequence[str] | None = None,
) -> dict:
    body: dict = {"seed": seed}
    if initial_sequence is not None:
        body["initial_sequence"] = list(initial_sequence)
    response = api.post("/routes", headers=headers, json=body)
    assert response.status_code == 201, response.text
    return response.json()

