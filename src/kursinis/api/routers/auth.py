"""Prisijungimas: slaptažodis tikrinamas serveryje, grąžinamas JWT."""

from __future__ import annotations

import sqlite3
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status

from ...infrastructure.slaptazodziai import verify_password
from ...infrastructure.sqlite_repozitorija import (
    SqliteUserRepository,
    UserRecord,
)
from ..deps import get_connection, get_current_user, get_settings
from ..schemas import LoginRequest, TokenResponse, UserResponse
from ..security import create_access_token
from ..settings import AppSettings

router = APIRouter(prefix="/auth", tags=["Prisijungimas"])


@router.post(
    "/login",
    response_model=TokenResponse,
    summary="Prisijungti ir gauti prieigos žetoną",
    responses={401: {"description": "Neteisingi prisijungimo duomenys"}},
)
def login(
    payload: LoginRequest,
    settings: Annotated[AppSettings, Depends(get_settings)],
    connection: Annotated[sqlite3.Connection, Depends(get_connection)],
) -> TokenResponse:
    user = SqliteUserRepository(connection).find(payload.email)
    if user is None or not verify_password(payload.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Neteisingas el. paštas arba slaptažodis.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    token, expires_in = create_access_token(
        subject=user.email,
        client_id=user.client_id,
        role=str(user.role),
        secret=settings.jwt_secret,
        ttl_seconds=settings.token_ttl_seconds,
        issuer=settings.issuer,
    )
    return TokenResponse(
        access_token=token,
        expires_in=expires_in,
        user=UserResponse(
            email=user.email,
            client_id=user.client_id,
            role=str(user.role),
        ),
    )


@router.get(
    "/me",
    response_model=UserResponse,
    summary="Kas aš (pagal prieigos žetoną)",
)
def me(user: Annotated[UserRecord, Depends(get_current_user)]) -> UserResponse:
    return UserResponse(
        email=user.email,
        client_id=user.client_id,
        role=str(user.role),
    )


__all__ = ["router"]
