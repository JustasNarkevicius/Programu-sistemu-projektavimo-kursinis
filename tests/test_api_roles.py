from __future__ import annotations


def test_kurjeris_gali_skaityti(api, kurjeris_a):
    for path in ("/orders", "/routes", "/clients/me"):
        response = api.get(path, headers=kurjeris_a)
        assert response.status_code == 200, (path, response.text)


def test_kurjeris_gali_generuoti_marsruta(api, kurjeris_a):
    response = api.post("/routes", headers=kurjeris_a, json={"seed": 0})

    assert response.status_code == 201, response.text
    marsrutas = response.json()
    assert marsrutas["client_id"] == "client_a"
    assert marsrutas["sequence"][0] == "S"
    assert marsrutas["sequence"][-1] == "S"
    assert marsrutas["total_minutes"] == marsrutas["steps"][-1]["total_minutes"]


def test_kurjeris_gali_redaguoti_savo_marsruta(api, kurjeris_a):
    marsrutas = api.post("/routes", headers=kurjeris_a, json={"seed": 0}).json()
    atvirksciai = list(reversed(marsrutas["sequence"][1:-1]))

    response = api.patch(
        f"/routes/{marsrutas['route_id']}",
        headers=kurjeris_a,
        json={"sequence": atvirksciai},
    )

    assert response.status_code == 200, response.text
    pakeistas = response.json()
    assert pakeistas["sequence"] == ["S", *atvirksciai, "S"]
    assert (
        api.get(f"/routes/{marsrutas['route_id']}", headers=kurjeris_a).json()
        == pakeistas
    )


def test_kurjeris_negali_keisti_kliento_nustatymu(api, kurjeris_a):
    response = api.put(
        "/clients/me",
        headers=kurjeris_a,
        json={"unload_minutes": 30},
    )

    assert response.status_code == 403
    body = response.json()
    assert body["error"] == "PermissionDeniedError"
    assert "courier" in body["detail"]
    nustatymai = api.get("/clients/me", headers=kurjeris_a).json()
    assert nustatymai["unload_minutes"] == 5


def test_kurjeris_negali_generuoti_uzsakymu(api, kurjeris_a):
    response = api.post(
        "/orders/generate",
        headers=kurjeris_a,
        json={"count": 5},
    )

    assert response.status_code == 403
    assert response.json()["error"] == "PermissionDeniedError"


def test_dispeceris_gali_generuoti_redaguoti_ir_keisti_nustatymus(
    api, dispeceris_a
):
    marsrutas = api.post("/routes", headers=dispeceris_a, json={"seed": 0})
    assert marsrutas.status_code == 201

    pakeistas = api.patch(
        f"/routes/{marsrutas.json()['route_id']}",
        headers=dispeceris_a,
        json={"sequence": list(marsrutas.json()["sequence"][1:-1])},
    )
    assert pakeistas.status_code == 200

    nustatymai = api.put(
        "/clients/me",
        headers=dispeceris_a,
        json={"unload_minutes": 4},
    )
    assert nustatymai.status_code == 200
    assert nustatymai.json()["unload_minutes"] == 4

    uzsakymai = api.post(
        "/orders/generate",
        headers=dispeceris_a,
        json={"count": 6},
    )
    assert uzsakymai.status_code == 201
    assert len(uzsakymai.json()["orders"]) == 6
