"""Maršrutai: generavimas, peržiūra ir rankinis redagavimas."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Path, status

from ...application.planavimo_servisas import PlanavimoServisas, RouteResult
from ...domain.models import Role, RouteRecord
from ..deps import get_planavimas, require_role
from ..schemas import (
    RouteEditRequest,
    RouteEvaluateRequest,
    RouteEvaluationResponse,
    RouteGenerateRequest,
    RouteListResponse,
    RouteResponse,
    RouteStepResponse,
    RouteSummaryResponse,
)

router = APIRouter(prefix="/routes", tags=["Maršrutai"])


def _summary(record: RouteRecord) -> RouteSummaryResponse:
    return RouteSummaryResponse(
        route_id=record.route_id,
        client_id=record.client_id,
        sequence=list(record.sequence),
        total_minutes=record.total_minutes,
        improved=record.improved,
        seed=record.seed,
        created_by=record.created_by,
        created_at=record.created_at,
    )


def _response(result: RouteResult) -> RouteResponse:
    summary = _summary(result.record)
    return RouteResponse(
        **summary.model_dump(),
        steps=[
            RouteStepResponse(
                index=step.index,
                address=step.address,
                travel_minutes=step.travel_minutes,
                unload_minutes=step.unload_minutes,
                total_minutes=step.total_minutes,
            )
            for step in result.steps
        ],
    )


@router.post(
    "",
    response_model=RouteResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Sugeneruoti optimalų maršrutą (dispečeris arba kurjeris)",
    responses={403: {"description": "Rolė neturi teisės"}},
)
def generate_route(
    plan: Annotated[PlanavimoServisas, Depends(get_planavimas)],
    user: Annotated[object, Depends(require_role(Role.DISPATCHER, Role.COURIER))],
    payload: RouteGenerateRequest | None = None,
) -> RouteResponse:
    request_data = payload or RouteGenerateRequest()
    result = plan.optimize(
        initial_sequence=request_data.initial_sequence,
        seed=request_data.seed,
        avoid_sequence=request_data.avoid_sequence,
    )
    return _response(result)


@router.post(
    "/evaluate",
    response_model=RouteEvaluationResponse,
    summary="Įvertinti seką neįrašant maršruto (abu vaidmenys)",
    responses={400: {"description": "Seka neatitinka užsakymų"}},
)
def evaluate_route(
    payload: RouteEvaluateRequest,
    plan: Annotated[PlanavimoServisas, Depends(get_planavimas)],
) -> RouteEvaluationResponse:
    result = plan.evaluate(payload.sequence)
    return RouteEvaluationResponse(
        sequence=list(result.sequence),
        total_minutes=result.total_minutes,
        steps=[
            RouteStepResponse(
                index=step.index,
                address=step.address,
                travel_minutes=step.travel_minutes,
                unload_minutes=step.unload_minutes,
                total_minutes=step.total_minutes,
            )
            for step in result.steps
        ],
    )


@router.get(
    "",
    response_model=RouteListResponse,
    summary="Kliento maršrutų istorija",
)
def list_routes(
    plan: Annotated[PlanavimoServisas, Depends(get_planavimas)],
) -> RouteListResponse:
    return RouteListResponse(
        client_id=plan.client_id,
        routes=[_summary(record) for record in plan.history()],
    )


@router.get(
    "/{route_id}",
    response_model=RouteResponse,
    summary="Vienas maršrutas su suskaidymu",
    responses={404: {"description": "Nerastas arba priklauso kitam klientui"}},
)
def get_route(
    plan: Annotated[PlanavimoServisas, Depends(get_planavimas)],
    route_id: Annotated[int, Path(ge=1)],
) -> RouteResponse:
    return _response(plan.view(route_id))


@router.patch(
    "/{route_id}",
    response_model=RouteResponse,
    summary="Koreguoti maršrutą rankiniu būdu (dispečeris arba kurjeris)",
    responses={
        403: {"description": "Rolė neturi teisės"},
        404: {"description": "Nerastas arba priklauso kitam klientui"},
    },
)
def edit_route(
    payload: RouteEditRequest,
    plan: Annotated[PlanavimoServisas, Depends(get_planavimas)],
    user: Annotated[object, Depends(require_role(Role.DISPATCHER, Role.COURIER))],
    route_id: Annotated[int, Path(ge=1)],
) -> RouteResponse:
    return _response(plan.edit(route_id, payload.sequence))


__all__ = ["router"]
