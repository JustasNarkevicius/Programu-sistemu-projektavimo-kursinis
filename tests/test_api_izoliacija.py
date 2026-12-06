from __future__ import annotations

from conftest import sugeneruoti_marsruta


def test_a_klientas_negali_perskaityti_b_kliento_marsruto(
    api, dispeceris_a, dispeceris_b
):
    marsrutas = sugeneruoti_marsruta(api, dispeceris_a, seed=0)

    response = api.get(f"/routes/{marsrutas['route_id']}", headers=dispeceris_b)

    assert response.status_code == 404
    assert response.json()["error"] == "RouteNotFoundError"


def test_a_klientas_negali_pakeisti_b_kliento_marsruto(
    api, dispeceris_a, dispeceris_b
):
    marsrutas = sugeneruoti_marsruta(api, dispeceris_a, seed=0)

    response = api.patch(
        f"/routes/{marsrutas['route_id']}",
        headers=dispeceris_b,
        json={"sequence": list(reversed(marsrutas["sequence"][1:-1]))},
    )

    assert response.status_code == 404
    nepakeistas = api.get(
        f"/routes/{marsrutas['route_id']}", headers=dispeceris_a
    ).json()
    assert nepakeistas["total_minutes"] == marsrutas["total_minutes"]
    assert nepakeistas["sequence"] == marsrutas["sequence"]


def test_uzsakymai_priklauso_tik_savo_klientui(api, dispeceris_a, dispeceris_b):
    uzsakymai_a = api.get("/orders", headers=dispeceris_a).json()
    uzsakymai_b = api.get("/orders", headers=dispeceris_b).json()

    assert uzsakymai_a["client_id"] == "client_a"
    assert uzsakymai_b["client_id"] == "client_b"
    assert {order["client_id"] for order in uzsakymai_a["orders"]} == {"client_a"}
    assert {order["client_id"] for order in uzsakymai_b["orders"]} == {"client_b"}
    adresai_a = {order["address"] for order in uzsakymai_a["orders"]}
    adresai_b = {order["address"] for order in uzsakymai_b["orders"]}
    assert adresai_a.isdisjoint(adresai_b)


def test_istorija_nerodo_svetimu_marsrutu(api, dispeceris_a, dispeceris_b):
    marsrutas = sugeneruoti_marsruta(api, dispeceris_a, seed=0)

    istorija_b = api.get("/routes", headers=dispeceris_b).json()

    assert istorija_b["client_id"] == "client_b"
    assert marsrutas["route_id"] not in [
        route["route_id"] for route in istorija_b["routes"]
    ]


def test_svetimo_kliento_id_uzklausos_parametre_ignoruojamas(api, dispeceris_a):
    response = api.get("/orders?client_id=client_b", headers=dispeceris_a)

    assert response.status_code == 200
    assert response.json()["client_id"] == "client_a"
    assert {order["client_id"] for order in response.json()["orders"]} == {"client_a"}


def test_klientas_mato_tik_savo_nustatymus(api, dispeceris_a, dispeceris_b):
    nustatymai_a = api.get("/clients/me", headers=dispeceris_a).json()
    nustatymai_b = api.get("/clients/me", headers=dispeceris_b).json()

    assert nustatymai_a["client_id"] == "client_a"
    assert nustatymai_b["client_id"] == "client_b"
