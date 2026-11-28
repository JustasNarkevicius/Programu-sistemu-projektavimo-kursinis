"""Klaidų ir konfliktų apdorojimo testai."""

from __future__ import annotations

from pathlib import Path

import pytest

from kursinis.application.marsruto_servisas import RoutingService
from kursinis.domain.errors import (
    ClientDataError,
    EmptyOrderListError,
    InvalidInitialRouteError,
    MissingAddressError,
    UnknownAddressError,
)
from kursinis.domain.models import Order
from kursinis.infrastructure.csv_duomenys import read_orders


def _order(order_id: str, address: str, client_id: str = "client_a") -> Order:
    return Order(order_id=order_id, address=address, client_id=client_id)


def test_unknown_address_raises_and_route_is_not_generated(matrix):
    """Adresas be matricos įrašo -> klaida, maršrutas negeneruojamas."""
    orders = [_order("1", "A"), _order("2", "D")]

    with pytest.raises(UnknownAddressError, match="'D'"):
        RoutingService().optimize("client_a", orders, matrix)


def test_missing_address_raises(matrix):
    """Užsakymas be pristatymo adreso -> klaida."""
    orders = [_order("1", "A"), _order("2", "  ")]

    with pytest.raises(MissingAddressError, match="'2'"):
        RoutingService().optimize("client_a", orders, matrix)


def test_empty_order_list_raises(matrix):
    """Nėra užsakymų -> maršrutas negeneruojamas."""
    with pytest.raises(EmptyOrderListError):
        RoutingService().optimize("client_a", [], matrix)


def test_invalid_initial_route_raises(matrix):
    """Pradinis maršrutas turi būti tų pačių adresų S...S permutacija."""
    orders = [_order("1", "A"), _order("2", "B")]

    with pytest.raises(InvalidInitialRouteError):
        RoutingService().optimize(
            "client_a", orders, matrix, initial_sequence=("S", "A", "B")
        )


def test_invalid_initial_route_rejects_repeated_stop(matrix):
    """Taisyklė Nr. 3: adresas maršrute gali pasikartoti tik kartą."""
    orders = [_order("1", "A"), _order("2", "B")]

    with pytest.raises(InvalidInitialRouteError, match="vieną kartą"):
        RoutingService().optimize(
            "client_a", orders, matrix, initial_sequence=("S", "A", "A", "B", "S")
        )


def test_negative_unload_minutes_rejected():
    """Konfigūracijos klaida aptinkama iškart kuriant paslaugą."""
    with pytest.raises(ValueError):
        RoutingService(unload_minutes=-1)


def test_malformed_orders_csv_raises_client_data_error(tmp_path: Path):
    """Blogos struktūros CSV failas -> aiški duomenų klaida."""
    path = tmp_path / "orders.csv"
    path.write_text("order_id,address\n1,A\n", encoding="utf-8")

    with pytest.raises(ClientDataError, match="order_id,address,client_id"):
        read_orders(path)


def test_unknown_address_error_names_the_missing_address(matrix):
    """Klaidos pranešimas įvardija nežinomą tašką, o ne žinomą kaimyną.

    ``matrix`` fixture turi S, A, B, C. Jei poros matricoje nėra, kaltas
    turi būti tas taškas, kurio matricoje tikrai nėra.
    """
    with pytest.raises(UnknownAddressError, match="'Z'"):
        matrix.minutes("A", "Z")

    with pytest.raises(UnknownAddressError, match="'Z'"):
        matrix.minutes("Z", "A")
