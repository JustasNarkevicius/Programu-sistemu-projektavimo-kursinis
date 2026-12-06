"""Priklausomybės: prisijungęs naudotojas, kliento saugykla, planavimo servisas.

Taisyklė: `client_id` imamas TIK iš pasirašyto žetono, niekada iš užklausos
kūno ar kelio parametro. Todėl naudotojas negali pasirinkti svetimo kliento
net pakeitęs užklausą.
"""

from __future__ import annotations

import sqlite3
from collections.abc import Iterator
from typing import Annotated

from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from ..application.planavimo_servisas import PlanavimoServisas
from ..domain.errors import PermissionDeniedError
from ..domain.models import DistanceMatrix, Order, Role
from ..infrastructure.csv_duomenys import TRAVEL_TIMES_FILE, read_distance_matrix
from ..infrastructure.duomenu_baze import connect
from ..infrastructure.kliento_duomenys import ClientScopedRepository
from ..infrastructure.sqlite_repozitorija import (
    SqliteClientStore,
    SqliteUserRepository,
    UserRecord,
)
from ..infrastructure.uzsakymu_biblioteka import OrderLibrary
from .security import TokenError, decode_access_token
from .settings import AppSettings

bearer_scheme = HTTPBearer(
    auto_error=False,
    description="Prisijungimo metu gautas JWT: `Authorization: Bearer <token>`",
)


def get_settings(request: Request) -> AppSettings:
    return request.app.state.settings


def get_connection(
    settings: Annotated[AppSettings, Depends(get_settings)],
) -> Iterator[sqlite3.Connection]:
    connection = connect(settings.database_path)
    try:
        yield connection
    finally:
        connection.close()


def get_matrix(
    settings: Annotated[AppSettings, Depends(get_settings)],
) -> DistanceMatrix:
    return read_distance_matrix(settings.data_root / TRAVEL_TIMES_FILE)


def get_library(
    settings: Annotated[AppSettings, Depends(get_settings)],
) -> OrderLibrary:
    return OrderLibrary(settings.data_root)


def get_current_user(
    credentials: Annotated[
        HTTPAuthorizationCredentials | None, Depends(bearer_scheme)
    ],
    settings: Annotated[AppSettings, Depends(get_settings)],
    connection: Annotated[sqlite3.Connection, Depends(get_connection)],
) -> UserRecord:
    if credentials is None or not credentials.credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Trūksta prisijungimo žetono.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    try:
        payload = decode_access_token(
            credentials.credentials,
            secret=settings.jwt_secret,
            issuer=settings.issuer,
        )
    except TokenError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=f"Netinkamas arba pasibaigęs žetonas: {exc}",
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc

    user = SqliteUserRepository(connection).find(payload.email)
    if user is None or user.client_id != payload.client_id:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Naudotojas neberastas arba žetonas nebeatitinka duomenų.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    if str(user.role) != payload.role:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Žetone nurodyta rolė nebeatitinka duomenų bazės.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    return user


def require_role(*roles: Role):
    allowed = {str(role) for role in roles}
    names = ", ".join(sorted(allowed))

    def dependency(
        user: Annotated[UserRecord, Depends(get_current_user)],
    ) -> UserRecord:
        if str(user.role) not in allowed:
            raise PermissionDeniedError(str(user.role), f"reikia rolės: {names}")
        return user

    return dependency


def get_store(
    user: Annotated[UserRecord, Depends(get_current_user)],
    connection: Annotated[sqlite3.Connection, Depends(get_connection)],
) -> SqliteClientStore:
    return SqliteClientStore(connection, user.client_id)


def get_csv_orders(
    user: Annotated[UserRecord, Depends(get_current_user)],
    settings: Annotated[AppSettings, Depends(get_settings)],
) -> list[Order]:
    """Pavyzdiniai kliento užsakymai iš `data/<klientas>/orders.csv`."""

    return ClientScopedRepository(user.client_id, settings.data_root).load_orders()


def get_planavimas(
    user: Annotated[UserRecord, Depends(get_current_user)],
    store: Annotated[SqliteClientStore, Depends(get_store)],
    matrix: Annotated[DistanceMatrix, Depends(get_matrix)],
    library: Annotated[OrderLibrary, Depends(get_library)],
) -> PlanavimoServisas:
    return PlanavimoServisas(store, matrix, created_by=user.email, library=library)


__all__ = [
    "bearer_scheme",
    "get_connection",
    "get_csv_orders",
    "get_current_user",
    "get_library",
    "get_matrix",
    "get_planavimas",
    "get_settings",
    "get_store",
    "require_role",
]
