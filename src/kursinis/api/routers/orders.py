"""Užsakymai: skaitymas abiem rolėms, generavimas – tik dispečeriui."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, status

from ...application.planavimo_servisas import PlanavimoServisas
from ...domain.models import Order, Role
from ..deps import get_csv_orders, get_planavimas, require_role
from ..schemas import GenerateOrdersRequest, OrderResponse, OrdersResponse

router = APIRouter(prefix="/orders", tags=["Užsakymai"])


def _orders_response(client_id: str, orders: list[Order]) -> OrdersResponse:
    return OrdersResponse(
        client_id=client_id,
        orders=[
            OrderResponse(
                order_id=order.order_id,
                address=order.address,
                client_id=order.client_id,
            )
            for order in orders
        ],
    )


@router.get("", response_model=OrdersResponse, summary="Kliento užsakymai")
def list_orders(
    plan: Annotated[PlanavimoServisas, Depends(get_planavimas)],
) -> OrdersResponse:
    return _orders_response(plan.client_id, plan.orders())


@router.post(
    "/generate",
    response_model=OrdersResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Sugeneruoti naujus užsakymus iš bibliotekos (dispečeris)",
    responses={403: {"description": "Rolė neturi teisės"}},
)
def generate_orders(
    payload: GenerateOrdersRequest,
    plan: Annotated[PlanavimoServisas, Depends(get_planavimas)],
    user: Annotated[object, Depends(require_role(Role.DISPATCHER))],
) -> OrdersResponse:
    orders = plan.generate_orders(count=payload.count, seed=payload.seed)
    return _orders_response(plan.client_id, orders)


@router.post(
    "/sample",
    response_model=OrdersResponse,
    summary="Grąžinti pavyzdinius kliento užsakymus iš CSV (dispečeris)",
    responses={403: {"description": "Rolė neturi teisės"}},
)
def restore_sample_orders(
    plan: Annotated[PlanavimoServisas, Depends(get_planavimas)],
    sample: Annotated[list[Order], Depends(get_csv_orders)],
    user: Annotated[object, Depends(require_role(Role.DISPATCHER))],
) -> OrdersResponse:
    orders = plan.set_orders(sample)
    return _orders_response(plan.client_id, orders)


__all__ = ["router"]
