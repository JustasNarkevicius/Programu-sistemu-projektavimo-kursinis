from __future__ import annotations

import httpx
import pytest
from fastapi.testclient import TestClient

from kursinis.web.api_client import ApiClient, ApiError

BASE_URL = "http://testserver"


def api_transport(api: TestClient) -> httpx.MockTransport:
    """Peradresuoja HTTP užklausas į tą patį FastAPI app (be tinklo)."""

    def handler(request: httpx.Request) -> httpx.Response:
        target = request.url.path
        if request.url.query:
            target = f"{target}?{request.url.query.decode()}"
        forwarded = {
            "Authorization": request.headers.get("Authorization", ""),
            "Content-Type": request.headers.get("Content-Type", ""),
        }
        response = api.request(
            request.method,
            target,
            content=request.content,
            headers=forwarded,
        )
        return httpx.Response(
            response.status_code,
            json=response.json() if response.content else None,
        )

    return httpx.MockTransport(handler)


def test_klientas_prisijungia_ir_naudoja_visa_sasajos_kelia(api):
    client = ApiClient(BASE_URL, transport=api_transport(api))

    session = client.login("dispatcher@client_a.lt", "slaptazodis")
    assert session.client_id == "client_a"
    assert session.role == "dispatcher"
    assert session.can_write is True
    assert session.can_configure is True

    authorized = client.with_token(session.token)
    orders = authorized.orders()
    assert len(orders) == 20
    assert {order["client_id"] for order in orders} == {"client_a"}

    assert authorized.settings()["unload_minutes"] == 5

    initial = [order["address"] for order in orders]
    route = authorized.create_route(initial_sequence=initial, seed=0)
    assert route["sequence"][0] == "S"
    assert route["total_minutes"] > 0

    evaluation = authorized.evaluate_route(route["sequence"][1:-1])
    assert evaluation["total_minutes"] == route["total_minutes"]

    edited = authorized.edit_route(route["route_id"], list(reversed(initial)))
    assert edited["route_id"] == route["route_id"]
    assert edited["total_minutes"] >= 0

    assert authorized.routes()[0]["route_id"] == route["route_id"]


def test_neteisingi_prisijungimo_duomenys_verciami_i_klaida(api):
    client = ApiClient(BASE_URL, transport=api_transport(api))

    with pytest.raises(ApiError) as info:
        client.login("dispatcher@client_a.lt", "ne tas")

    assert info.value.status_code == 401
    assert info.value.is_auth_error is True
    assert "Neteisingas" in str(info.value)


def test_roles_klaida_atpazistama(api):
    client = ApiClient(BASE_URL, transport=api_transport(api))
    session = client.login("kurjeris@client_a.lt", "slaptazodis")
    authorized = client.with_token(session.token)

    assert authorized.orders()
    # Kurjeris maršrutą generuoja pats, bet kliento nustatymų nekeičia.
    assert session.can_write is True
    assert session.can_configure is False

    with pytest.raises(ApiError) as info:
        authorized.update_settings(unload_minutes=30)

    assert info.value.status_code == 403
    assert info.value.is_permission_error is True
    assert info.value.error == "PermissionDeniedError"


def test_nera_serverio_meta_suprantama_klaida():
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("connection refused", request=request)

    client = ApiClient(BASE_URL, transport=httpx.MockTransport(handler))

    with pytest.raises(ApiError) as info:
        client.health()

    assert info.value.status_code is None
    assert "Nepavyksta prisijungti prie API" in str(info.value)


def test_svetimo_marstruto_klaida_verciama_i_404(api):
    client = ApiClient(BASE_URL, transport=api_transport(api))
    a = client.login("dispatcher@client_a.lt", "slaptazodis")
    b = client.login("dispatcher@client_b.lt", "slaptazodis")

    route = client.with_token(a.token).create_route(seed=0)

    with pytest.raises(ApiError) as info:
        client.with_token(b.token).route(route["route_id"])

    assert info.value.status_code == 404
    assert info.value.error == "RouteNotFoundError"
