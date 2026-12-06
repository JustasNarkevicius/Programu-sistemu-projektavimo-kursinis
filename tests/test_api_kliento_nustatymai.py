from __future__ import annotations


def test_kliento_nustatymai_issisaugomi(api, dispeceris_a):
    response = api.put(
        "/clients/me",
        headers=dispeceris_a,
        json={"unload_minutes": 7, "default_order_count": 9},
    )

    assert response.status_code == 200
    assert response.json() == {
        "client_id": "client_a",
        "unload_minutes": 7,
        "default_order_count": 9,
    }
    assert api.get("/clients/me", headers=dispeceris_a).json() == response.json()


def test_isdavimo_trukme_keicia_tik_to_kliento_rezultata(
    api, dispeceris_a, dispeceris_b
):
    pradinis_a = api.post("/routes", headers=dispeceris_a, json={"seed": 0}).json()
    pradinis_b = api.post("/routes", headers=dispeceris_b, json={"seed": 0}).json()
    uzsakymu_a = len(api.get("/orders", headers=dispeceris_a).json()["orders"])

    api.put("/clients/me", headers=dispeceris_a, json={"unload_minutes": 10})

    pakeistas_a = api.post("/routes", headers=dispeceris_a, json={"seed": 0}).json()
    pakeistas_b = api.post("/routes", headers=dispeceris_b, json={"seed": 0}).json()

    assert pradinis_a["sequence"] == pakeistas_a["sequence"]
    assert pakeistas_a["total_minutes"] - pradinis_a["total_minutes"] == 5 * uzsakymu_a
    assert pakeistas_b["total_minutes"] == pradinis_b["total_minutes"]
    assert pakeistas_b["sequence"] == pradinis_b["sequence"]


def test_uzsakymu_skaicius_imamas_is_kliento_nustatymu(api, dispeceris_a):
    api.put("/clients/me", headers=dispeceris_a, json={"default_order_count": 7})

    response = api.post("/orders/generate", headers=dispeceris_a, json={})

    assert response.status_code == 201
    uzsakymai = response.json()["orders"]
    assert len(uzsakymai) == 7
    assert {order["client_id"] for order in uzsakymai} == {"client_a"}


def test_neteisingi_nustatymai_atmetami(api, dispeceris_a):
    response = api.put(
        "/clients/me",
        headers=dispeceris_a,
        json={"unload_minutes": -1},
    )

    assert response.status_code == 422
