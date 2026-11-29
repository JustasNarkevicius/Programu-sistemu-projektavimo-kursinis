from __future__ import annotations

from pathlib import Path

import pytest

from kursinis.application.marsruto_servisas import RoutingService
from kursinis.domain.errors import ClientDataError, CrossClientAccessError
from kursinis.infrastructure.kliento_duomenys import ClientScopedRepository

DATA_ROOT = Path(__file__).resolve().parents[1] / "data"


def test_repozitorija_grazina_tik_savo_kliento_uzsakymus():
    orders_a = ClientScopedRepository("client_a", DATA_ROOT).load_orders()
    orders_b = ClientScopedRepository("client_b", DATA_ROOT).load_orders()

    assert orders_a and orders_b
    assert {order.client_id for order in orders_a} == {"client_a"}
    assert {order.client_id for order in orders_b} == {"client_b"}
    assert {order.address for order in orders_a}.isdisjoint(
        {order.address for order in orders_b}
    )


def test_servisas_atmeta_kito_kliento_uzsakyma():
    service = RoutingService()
    repository_a = ClientScopedRepository("client_a", DATA_ROOT)
    matrix_a = repository_a.load_matrix()

    foreign_order = ClientScopedRepository("client_b", DATA_ROOT).load_orders()[0]

    assert matrix_a.has(foreign_order.address)
    with pytest.raises(CrossClientAccessError, match="client_b"):
        service.optimize("client_a", [foreign_order], matrix_a)


def test_klientu_duomenys_nenuteka_tarp_klientu():
    service = RoutingService()

    results = {}
    for client_id in ("client_a", "client_b"):
        repository = ClientScopedRepository(client_id, DATA_ROOT)
        orders = repository.load_orders()
        route = service.optimize(client_id, orders, repository.load_matrix())
        results[client_id] = route.sequence

    assert results["client_a"] != results["client_b"]
    assert set(results["client_a"][1:-1]).isdisjoint(results["client_b"][1:-1])


def test_keliones_laiku_matrica_yra_bendra_abiem_klientams():
    repository_a = ClientScopedRepository("client_a", DATA_ROOT)
    repository_b = ClientScopedRepository("client_b", DATA_ROOT)

    assert repository_a.matrix_path == repository_b.matrix_path
    assert repository_a.matrix_path == DATA_ROOT / "travel_times.csv"

    matrix_a = repository_a.load_matrix()
    matrix_b = repository_b.load_matrix()
    assert matrix_a.known_addresses() == matrix_b.known_addresses()

    assert {"Klaipeda", "Pilies g. 12"} <= matrix_a.known_addresses()
    assert matrix_a.minutes("Klaipeda", "Pilies g. 12") > 0

    assert repository_a.orders_path != repository_b.orders_path
    assert repository_a.orders_path.parent.name == "client_a"


def test_neegzistuojantis_klientas_meta_duomenu_klaida():
    with pytest.raises(ClientDataError, match="nerastas"):
        ClientScopedRepository("client_c", DATA_ROOT)


@pytest.mark.parametrize("client_id", ["../data", "", "client.a"])
def test_netinkamas_kliento_id_atmetamas(client_id):
    with pytest.raises(ClientDataError):
        ClientScopedRepository(client_id, DATA_ROOT)
