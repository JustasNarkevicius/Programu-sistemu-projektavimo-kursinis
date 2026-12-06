from __future__ import annotations

from conftest import sugeneruoti_marsruta


def test_ivertinimas_gražina_laikus_ir_neįrašo_istorijos(api, dispeceris_a):
    marsrutas = sugeneruoti_marsruta(api, dispeceris_a, seed=0)
    stotele_tik = marsrutas["sequence"][1:-1]

    response = api.post(
        "/routes/evaluate",
        headers=dispeceris_a,
        json={"sequence": stotele_tik},
    )

    assert response.status_code == 200
    ivertinimas = response.json()
    assert ivertinimas["sequence"] == marsrutas["sequence"]
    assert ivertinimas["total_minutes"] == marsrutas["total_minutes"]
    assert ivertinimas["steps"][-1]["total_minutes"] == marsrutas["total_minutes"]

    istorija = api.get("/routes", headers=dispeceris_a).json()["routes"]
    assert len(istorija) == 1


def test_ivertinimas_atmeta_neteisinga_seka(api, dispeceris_a):
    response = api.post(
        "/routes/evaluate",
        headers=dispeceris_a,
        json={"sequence": ["Ne toks adresas"]},
    )

    assert response.status_code == 400
    assert response.json()["error"] == "InvalidInitialRouteError"


def test_kurjeris_gali_ivertinti_seka(api, kurjeris_a):
    uzsakymai = api.get("/orders", headers=kurjeris_a).json()["orders"]
    seka = [order["address"] for order in uzsakymai]

    response = api.post(
        "/routes/evaluate",
        headers=kurjeris_a,
        json={"sequence": seka},
    )

    assert response.status_code == 200
    assert response.json()["sequence"][0] == "S"


def test_pavyzdiniai_uzsakymai_atkuria_csv_imti(api, dispeceris_a):
    pradiniai = api.get("/orders", headers=dispeceris_a).json()["orders"]
    api.post("/orders/generate", headers=dispeceris_a, json={"count": 5})
    assert len(api.get("/orders", headers=dispeceris_a).json()["orders"]) == 5

    response = api.post("/orders/sample", headers=dispeceris_a)

    assert response.status_code == 200
    atkurti = response.json()["orders"]
    assert len(atkurti) == len(pradiniai)
    assert [order["order_id"] for order in atkurti] == [
        order["order_id"] for order in pradiniai
    ]


def test_kurjeris_negali_atkurti_pavyzdiniu_uzsakymu(api, kurjeris_a):
    response = api.post("/orders/sample", headers=kurjeris_a)

    assert response.status_code == 403
