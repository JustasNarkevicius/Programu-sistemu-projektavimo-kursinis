"""Klientų (tenant) duomenų izoliacijos testai.

Tikrinama, kad atskyrimą užtikrintų sistemos logika, o ne sąsaja.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from kursinis.application.marsruto_servisas import RoutingService
from kursinis.domain.errors import CrossClientAccessError
from kursinis.domain.models import Order
from kursinis.infrastructure.kliento_duomenys import ClientScopedRepository

DATA_ROOT = Path(__file__).resolve().parents[1] / "data"


def test_repository_returns_only_own_client_orders():
    """client_a kontekste kraunami tik client_a užsakymai."""
    orders_a = ClientScopedRepository("client_a", DATA_ROOT).load_orders()
    orders_b = ClientScopedRepository("client_b", DATA_ROOT).load_orders()

    assert orders_a and orders_b
    assert {order.client_id for order in orders_a} == {"client_a"}
    assert {order.client_id for order in orders_b} == {"client_b"}
    assert {order.address for order in orders_a}.isdisjoint(
        {order.address for order in orders_b}
    )


def test_cross_client_order_is_rejected_by_service():
    """client_b užsakymas client_a kontekste -> prieiga uždrausta."""
    service = RoutingService()
    repository_a = ClientScopedRepository("client_a", DATA_ROOT)
    matrix_a = repository_a.load_matrix()

    foreign_order = ClientScopedRepository("client_b", DATA_ROOT).load_orders()[0]

    with pytest.raises(CrossClientAccessError, match="client_b"):
        service.optimize("client_a", [foreign_order], matrix_a)


def test_service_rejects_mixed_clients_in_one_batch():
    """Mišrus krepšelis atmetamas – dalinis nutekėjimas neįmanomas."""
    service = RoutingService()
    repository = ClientScopedRepository("client_a", DATA_ROOT)
    orders_a = repository.load_orders()
    order_b = ClientScopedRepository("client_b", DATA_ROOT).load_orders()[0]

    with pytest.raises(CrossClientAccessError):
        service.optimize("client_a", [*orders_a, order_b], repository.load_matrix())


def test_no_data_leak_between_clients():
    """Matrica bendra, bet užsakymai skirtingi – rezultatai nesikerta.

    Nuo tada, kai kelionės laikų matrica yra viena visiems klientams,
    atskyrimo įrodymas remiasi ne matrica, o užsakymų priklausomybe
    klientui: kiekvienas klientas maršrutą stato tik iš savo adresų.
    """
    service = RoutingService()

    results = {}
    for client_id in ("client_a", "client_b"):
        repository = ClientScopedRepository(client_id, DATA_ROOT)
        orders = repository.load_orders()
        route = service.optimize(client_id, orders, repository.load_matrix())
        results[client_id] = route.sequence

    assert results["client_a"] != results["client_b"]
    assert set(results["client_a"][1:-1]).isdisjoint(results["client_b"][1:-1])


def test_matrix_is_shared_between_clients():
    """Viena bendra matrica aptarnauja abu klientus."""
    repository_a = ClientScopedRepository("client_a", DATA_ROOT)
    repository_b = ClientScopedRepository("client_b", DATA_ROOT)

    assert repository_a.matrix_path == repository_b.matrix_path
    assert repository_a.matrix_path == DATA_ROOT / "travel_times.csv"

    matrix_a = repository_a.load_matrix()
    matrix_b = repository_b.load_matrix()
    assert matrix_a.known_addresses() == matrix_b.known_addresses()

    # Bendra matrica apima abiejų klientų tinklus...
    assert {"Klaipeda", "Pilies g. 12"} <= matrix_a.known_addresses()
    assert matrix_a.minutes("Klaipeda", "Pilies g. 12") > 0

    # ...o užsakymai lieka atskiruose kliento kataloguose.
    assert repository_a.orders_path != repository_b.orders_path
    assert repository_a.orders_path.parent.name == "client_a"


def test_shared_matrix_does_not_bypass_client_scope():
    """Bendroje matricoje esant svetimam adresui, svetimas užsakymas vis tiek atmetamas."""
    repository_a = ClientScopedRepository("client_a", DATA_ROOT)
    matrix = repository_a.load_matrix()
    foreign_order = ClientScopedRepository("client_b", DATA_ROOT).load_orders()[0]

    # Adresas matricoje yra (matrica bendra)...
    assert matrix.has(foreign_order.address)
    # ...bet užsakymas client_a kontekste neapdorojamas.
    with pytest.raises(CrossClientAccessError):
        RoutingService().optimize("client_a", [foreign_order], matrix)


def test_repository_rejects_order_owned_by_other_client(matrix):
    """Atskyrimą užtikrina repozitorija, o ne failo vieta."""
    repository = ClientScopedRepository("client_a", DATA_ROOT)

    with pytest.raises(CrossClientAccessError, match="client_b"):
        repository._assert_owned(Order("X", "A", "client_b"))

    # Savo kliento užsakymas praeina be klaidos.
    own = Order("Y", "A", "client_a")
    assert repository._assert_owned(own) is own


def test_unknown_client_directory_raises():
    """Neegzistuojantis klientas nepraeina tyliai."""
    from kursinis.domain.errors import ClientDataError

    with pytest.raises(ClientDataError, match="nerastas"):
        ClientScopedRepository("client_c", DATA_ROOT)
