"""Prieigos raktai (JWT) ir autentifikavimo klaidos."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

import jwt

ALGORITHM = "HS256"


class TokenError(Exception):
    """Netinkamas, pasibaigęs arba svetimu raktu pasirašytas žetonas."""


@dataclass(frozen=True)
class TokenPayload:

    email: str
    client_id: str
    role: str
    expires_at: datetime


def create_access_token(
    *,
    subject: str,
    client_id: str,
    role: str,
    secret: str,
    ttl_seconds: int,
    issuer: str,
) -> tuple[str, int]:
    """Sukuria JWT; grąžina (žetonas, galiojimo trukmė sekundėmis)."""

    now = datetime.now(UTC)
    expires_at = now + timedelta(seconds=ttl_seconds)
    token = jwt.encode(
        {
            "sub": subject,
            "client_id": client_id,
            "role": role,
            "iss": issuer,
            "iat": int(now.timestamp()),
            "exp": int(expires_at.timestamp()),
        },
        secret,
        algorithm=ALGORITHM,
    )
    return token, ttl_seconds


def decode_access_token(
    token: str,
    *,
    secret: str,
    issuer: str,
) -> TokenPayload:
    try:
        claims = jwt.decode(
            token,
            secret,
            algorithms=[ALGORITHM],
            issuer=issuer,
            options={"require": ["exp", "iat", "sub", "client_id", "role"]},
        )
    except jwt.PyJWTError as exc:
        raise TokenError(str(exc)) from exc

    return TokenPayload(
        email=str(claims["sub"]),
        client_id=str(claims["client_id"]),
        role=str(claims["role"]),
        expires_at=datetime.fromtimestamp(int(claims["exp"]), tz=UTC),
    )


__all__ = ["TokenError", "TokenPayload", "create_access_token", "decode_access_token"]
