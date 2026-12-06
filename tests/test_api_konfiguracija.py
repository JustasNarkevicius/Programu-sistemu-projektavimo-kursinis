from __future__ import annotations

from pathlib import Path

import pytest

from kursinis.api.settings import AppSettings

KURSINIS_VARS = (
    "KURSINIS_DB",
    "KURSINIS_DATA",
    "KURSINIS_JWT_SECRET",
    "KURSINIS_TOKEN_TTL",
    "KURSINIS_ISSUER",
    "KURSINIS_DEMO_PASSWORD",
)


@pytest.fixture(autouse=True)
def clean_env(monkeypatch):
    for name in KURSINIS_VARS:
        monkeypatch.delenv(name, raising=False)


def test_numatytosios_reiksmes_kaip_dokumentuota(monkeypatch):
    settings = AppSettings.from_env()

    assert settings.database_path == Path("data") / "kursinis.db"
    assert settings.data_root == Path("data")
    assert settings.token_ttl_seconds == 3600
    assert settings.uses_default_secret is True


def test_aplinkos_kintamieji_keicia_konfiguracija(monkeypatch):
    monkeypatch.setenv("KURSINIS_DB", "/db/kursinis.db")
    monkeypatch.setenv("KURSINIS_DATA", "/app/data")
    monkeypatch.setenv("KURSINIS_JWT_SECRET", "r" * 40)
    monkeypatch.setenv("KURSINIS_TOKEN_TTL", "120")
    monkeypatch.setenv("KURSINIS_ISSUER", "kursinis-api-test")
    monkeypatch.setenv("KURSINIS_DEMO_PASSWORD", "kitas-slaptazodis")

    settings = AppSettings.from_env()

    assert settings.database_path == Path("/db/kursinis.db")
    assert settings.data_root == Path("/app/data")
    assert settings.token_ttl_seconds == 120
    assert settings.issuer == "kursinis-api-test"
    assert settings.demo_password == "kitas-slaptazodis"
    assert settings.uses_default_secret is False


def test_konteinerio_konfiguracija_atskiria_db_nuo_csv(monkeypatch):
    """Tomas montuojamas į /db, todėl CSV failai lieka image'e."""

    monkeypatch.setenv("KURSINIS_DB", "/db/kursinis.db")
    monkeypatch.setenv("KURSINIS_DATA", "/app/data")

    settings = AppSettings.from_env()

    assert settings.database_path.parent == Path("/db")
    assert settings.database_path.parent != settings.data_root
    assert (settings.data_root / "travel_times.csv").name == "travel_times.csv"
