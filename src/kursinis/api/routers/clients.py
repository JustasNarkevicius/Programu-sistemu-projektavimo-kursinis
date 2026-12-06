"""Kliento konfigūracija: kiekvienas klientas turi savo nustatymus."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends

from ...application.planavimo_servisas import PlanavimoServisas
from ...domain.models import ClientSettings, Role
from ..deps import get_planavimas, require_role
from ..schemas import ClientSettingsResponse, ClientSettingsUpdate

router = APIRouter(prefix="/clients", tags=["Klientas"])


def _response(settings: ClientSettings) -> ClientSettingsResponse:
    return ClientSettingsResponse(
        client_id=settings.client_id,
        unload_minutes=settings.unload_minutes,
        default_order_count=settings.default_order_count,
    )


@router.get(
    "/me",
    response_model=ClientSettingsResponse,
    summary="Mano kliento nustatymai",
)
def read_settings(
    plan: Annotated[PlanavimoServisas, Depends(get_planavimas)],
) -> ClientSettingsResponse:
    return _response(plan.settings())


@router.put(
    "/me",
    response_model=ClientSettingsResponse,
    summary="Keisti savo kliento nustatymus (dispečeris)",
    responses={403: {"description": "Rolė neturi teisės"}},
)
def update_settings(
    payload: ClientSettingsUpdate,
    plan: Annotated[PlanavimoServisas, Depends(get_planavimas)],
    user: Annotated[object, Depends(require_role(Role.DISPATCHER))],
) -> ClientSettingsResponse:
    settings = plan.update_settings(
        unload_minutes=payload.unload_minutes,
        default_order_count=payload.default_order_count,
    )
    return _response(settings)


__all__ = ["router"]
