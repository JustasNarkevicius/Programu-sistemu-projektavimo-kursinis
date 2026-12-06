from __future__ import annotations

from conftest import sugeneruoti_marsruta

from kursinis.domain.models import Order
from kursinis.infrastructure.duomenu_baze import connect
from kursinis.infrastructure.sqlite_repozitorija import SqliteClientStore


def test_sugeneruotas_marsrutas_prasideda_ir_baigiasi_sandelyje(api, dispeceris_a):
    marsrutas = sugeneruoti_marsruta(api, dispeceris_a, seed=0)
    adresai = [order["address"] for order in api.get("/orders", headers=dispeceris_a).json()["orders"]]

    assert marsrutas["sequence"][0] == "S"
    assert marsrutas["sequence"][-1] == "S"
    assert set(marsrutas["sequence"][1:-1]) == set(adresai)
    assert len(marsrutas["sequence"]) == len(set(adresai)) + 2
    assert marsrutas["improved"] is True


def test_suskaidymas_sutampa_su_bendra_trukme(api, dispeceris_a):
    marsrutas = sugeneruoti_marsruta(api, dispeceris_a, seed=0)

    zingsniai = marsrutas["steps"]
    assert zingsniai[-1]["address"] == "S"
    assert zingsniai[-1]["total_minutes"] == marsrutas["total_minutes"]
    assert zingsniai[-1]["unload_minutes"] == 0
    assert sum(step["travel_minutes"] + step["unload_minutes"] for step in zingsniai) == (
        marsrutas["total_minutes"]
    )


def test_jau_optimalus_pradinis_marstrutas_nepagerinamas(api, dispeceris_a):
    pirmas = sugeneruoti_marsruta(api, dispeceris_a, seed=0)

    antras = sugeneruoti_marsruta(
        api,
        dispeceris_a,
        seed=0,
        initial_sequence=pirmas["sequence"],
    )

    assert antras["sequence"] == pirmas["sequence"]
    assert antras["total_minutes"] == pirmas["total_minutes"]
    assert antras["improved"] is False


def test_rankinis_redagavimas_pakeicia_marstruta(api, dispeceris_a):
    marsrutas = sugeneruoti_marsruta(api, dispeceris_a, seed=0)
    atvirksciai = list(reversed(marsrutas["sequence"][1:-1]))

    response = api.patch(
        f"/routes/{marsrutas['route_id']}",
        headers=dispeceris_a,
        json={"sequence": atvirksciai},
    )

    assert response.status_code == 200
    pakeistas = response.json()
    assert pakeistas["sequence"] == ["S", *atvirksciai, "S"]
    assert pakeistas["total_minutes"] == pakeistas["steps"][-1]["total_minutes"]
    assert api.get(f"/routes/{marsrutas['route_id']}", headers=dispeceris_a).json() == (
        pakeistas
    )


def test_istorija_rodo_naujausia_pirmiau(api, dispeceris_a):
    pirmas = sugeneruoti_marsruta(api, dispeceris_a, seed=1)
    antras = sugeneruoti_marsruta(api, dispeceris_a, seed=2)

    istorija = api.get("/routes", headers=dispeceris_a).json()

    assert istorija["client_id"] == "client_a"
    assert [route["route_id"] for route in istorija["routes"]] == [
        antras["route_id"],
        pirmas["route_id"],
    ]
    assert "steps" not in istorija["routes"][0]


def test_svetimas_adresas_pradineje_sekoje_meta_400(api, dispeceris_a):
    response = api.post(
        "/routes",
        headers=dispeceris_a,
        json={"initial_sequence": ["Nera tokio adreso"]},
    )

    assert response.status_code == 400
    body = response.json()
    assert body["error"] == "InvalidInitialRouteError"
    assert "Nera tokio adreso" in body["detail"]


def test_netinkama_pradine_seka_meta_400(api, dispeceris_a):
    response = api.post(
        "/routes",
        headers=dispeceris_a,
        json={"initial_sequence": ["Seimyniskiu g. 3"]},
    )

    assert response.status_code == 400
    assert response.json()["error"] == "InvalidInitialRouteError"


def test_marstruto_be_kuno_uzklausa_taip_pat_veikia(api, dispeceris_a):
    response = api.post("/routes", headers=dispeceris_a)

    assert response.status_code == 201
    assert response.json()["sequence"][0] == "S"


def test_uzsakymas_be_adreso_matricoje_meta_400(api, api_settings, dispeceris_a):
    connection = connect(api_settings.database_path)
    try:
        store = SqliteClientStore(connection, "client_a")
        store.replace_orders(
            [*store.list_orders(), Order("X-99", "Nezinomas adresas 1", "client_a")]
        )
    finally:
        connection.close()

    response = api.post("/routes", headers=dispeceris_a)

    assert response.status_code == 400
    body = response.json()
    assert body["error"] == "UnknownAddressError"
    assert "Nezinomas adresas 1" in body["detail"]
