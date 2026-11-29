"""Klaidų ir konfliktų apdorojimo testai."""

from __future__ import annotations

from pathlib import Path

import pytest

from kursinis.application.marsruto_servisas import RoutingService
from kursinis.domain.errors import (
    ClientDataError,
    EmptyOrderListError,
    InvalidInitialRouteError,
    UnknownAddressError,
)
from kursinis.domain.models import Order
from kursinis.infrastructure.csv_duomenys import read_orders


def _order(order_id: str, address: str, client_id: str = "client_a") -> Order:
    return Order(order_id=order_id, address=address, client_id=client_id)


def test_nezinomas_adresas_meta_klaida_ir_marstrutas_negeneruojamas(matrix):
    """Adresas be matricos įrašo -> klaida, maršrutas negeneruojamas."""
    orders = [_order("1", "A"), _order("2", "D")]

    with pytest.raises(UnknownAddressError, match="'D'"):
        RoutingService().optimize("client_a", orders, matrix)


def test_tuscias_uzsakymu_sarasas_atmetamas(matrix):
    """Nėra užsakymų -> maršrutas negeneruojamas."""
    with pytest.raises(EmptyOrderListError):
        RoutingService().optimize("client_a", [], matrix)


def test_pradine_seka_su_pasikartojanciu_adresu_atmetama(matrix):
    """Taisyklė Nr. 3: adresas maršrute gali pasikartoti tik kartą."""
    orders = [_order("1", "A"), _order("2", "B")]

    with pytest.raises(InvalidInitialRouteError, match="vieną kartą"):
        RoutingService().optimize(
            "client_a", orders, matrix, initial_sequence=("S", "A", "A", "B", "S")
        )


def test_blogos_strukturos_uzsakymu_csv_metama_duomenu_klaida(tmp_path: Path):
    """Blogos struktūros CSV failas -> aiški duomenų klaida."""
    path = tmp_path / "orders.csv"
    path.write_text("order_id,address\n1,A\n", encoding="utf-8")

    with pytest.raises(ClientDataError, match="order_id,address,client_id"):
        read_orders(path)


def test_nezinomo_adreso_klaida_ivardija_butent_ta_adresa(matrix):
    """Klaidos pranešimas įvardija nežinomą tašką, o ne žinomą kaimyną.

    ``matrix`` fixture turi S, A, B, C. Jei poros matricoje nėra, kaltas
    turi būti tas taškas, kurio matricoje tikrai nėra.
    """
    with pytest.raises(UnknownAddressError, match="'Z'"):
        matrix.minutes("A", "Z")

    with pytest.raises(UnknownAddressError, match="'Z'"):
        matrix.minutes("Z", "A")


