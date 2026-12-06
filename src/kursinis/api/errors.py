"""Domeno klaidų atvaizdavimas į HTTP atsakymų kodus."""

from __future__ import annotations

from fastapi import FastAPI, Request, status
from fastapi.responses import JSONResponse

from ..domain.errors import (
    AuthenticationError,
    ClientDataError,
    CrossClientAccessError,
    EmptyOrderListError,
    InvalidInitialRouteError,
    InvalidRouteError,
    MissingAddressError,
    OrderGenerationError,
    PermissionDeniedError,
    RouteError,
    RouteNotFoundError,
    UnknownAddressError,
)

# Konkrečiausios klaidos pirmiau: nuo jų priklauso atsakymo kodas.
STATUS_CODES: tuple[tuple[type[Exception], int], ...] = (
    (RouteNotFoundError, status.HTTP_404_NOT_FOUND),
    (ClientDataError, status.HTTP_404_NOT_FOUND),
    (AuthenticationError, status.HTTP_401_UNAUTHORIZED),
    (CrossClientAccessError, status.HTTP_403_FORBIDDEN),
    (PermissionDeniedError, status.HTTP_403_FORBIDDEN),
    (EmptyOrderListError, status.HTTP_400_BAD_REQUEST),
    (MissingAddressError, status.HTTP_400_BAD_REQUEST),
    (UnknownAddressError, status.HTTP_400_BAD_REQUEST),
    (InvalidInitialRouteError, status.HTTP_400_BAD_REQUEST),
    (InvalidRouteError, status.HTTP_400_BAD_REQUEST),
    (OrderGenerationError, status.HTTP_400_BAD_REQUEST),
)


def status_code_for(error: RouteError) -> int:
    for error_type, code in STATUS_CODES:
        if isinstance(error, error_type):
            return code
    return status.HTTP_400_BAD_REQUEST


def register_exception_handlers(app: FastAPI) -> None:
    @app.exception_handler(RouteError)
    async def route_error_handler(request: Request, exc: RouteError) -> JSONResponse:
        headers = None
        if isinstance(exc, AuthenticationError):
            headers = {"WWW-Authenticate": "Bearer"}
        return JSONResponse(
            status_code=status_code_for(exc),
            content={
                "detail": str(exc),
                "error": type(exc).__name__,
                "path": request.url.path,
            },
            headers=headers,
        )


__all__ = ["register_exception_handlers", "status_code_for"]
