from __future__ import annotations

import pytest

from kursinis.api.security import create_access_token


def test_prisijungimas_grazina_zetona_ir_klienta(api):
    response = api.post(
        "/auth/login",
        json={"email": "dispatcher@client_a.lt", "password": "slaptazodis"},
    )

    assert response.status_code == 200
    body = response.json()
    assert body["token_type"] == "bearer"
    assert body["expires_in"] == 600
    assert body["user"] == {
        "email": "dispatcher@client_a.lt",
        "client_id": "client_a",
        "role": "dispatcher",
    }
    assert body["access_token"]


def test_neteisingas_slaptazodis_atmetamas(api):
    response = api.post(
        "/auth/login",
        json={"email": "dispatcher@client_a.lt", "password": "ne tas"},
    )

    assert response.status_code == 401
    assert "Neteisingas" in response.json()["detail"]
    assert response.headers["WWW-Authenticate"] == "Bearer"


def test_uzklausa_be_zetono_atmetama(api):
    response = api.get("/orders")

    assert response.status_code == 401
    assert "žetono" in response.json()["detail"]


def test_svetimu_raktu_pasirasyto_zetono_atmetamas(api):
    token, _ = create_access_token(
        subject="dispatcher@client_a.lt",
        client_id="client_a",
        role="dispatcher",
        secret="kitas-raktas-kitas-raktas-kitas-raktas",
        ttl_seconds=600,
        issuer="kursinis-api-test",
    )

    response = api.get("/orders", headers={"Authorization": f"Bearer {token}"})

    assert response.status_code == 401


def test_me_grazina_prisijungusi_naudotoja(api, kurjeris_a):
    response = api.get("/auth/me", headers=kurjeris_a)

    assert response.status_code == 200
    assert response.json()["email"] == "kurjeris@client_a.lt"
    assert response.json()["role"] == "courier"


def test_health_rodo_uzpildyta_duomenu_baze(api):
    response = api.get("/health")

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["clients"] == 2
    assert body["users"] == 4


@pytest.mark.parametrize("email", ["dispatcher@client_a.lt", "kurjeris@client_a.lt"])
def test_abu_client_a_naudotojai_prisijungia(api, email):
    response = api.post(
        "/auth/login",
        json={"email": email, "password": "slaptazodis"},
    )

    assert response.status_code == 200
    assert response.json()["user"]["client_id"] == "client_a"
