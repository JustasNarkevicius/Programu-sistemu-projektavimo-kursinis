"""Slaptažodžių maiša (stdlib, be išorinių priklausomybių)."""

from __future__ import annotations

import hashlib
import hmac
import secrets

ALGORITHM = "pbkdf2_sha256"
ITERATIONS = 120_000
SALT_BYTES = 16


def hash_password(password: str) -> str:
    """Grąžina `pbkdf2_sha256$iteracijos$druska$maiša` formato eilutę."""

    if not password:
        raise ValueError("Slaptažodis negali būti tuščias.")
    salt = secrets.token_hex(SALT_BYTES)
    digest = _derive(password, salt, ITERATIONS)
    return f"{ALGORITHM}${ITERATIONS}${salt}${digest}"


def verify_password(password: str, stored: str) -> bool:
    try:
        algorithm, iterations, salt, expected = stored.split("$", 3)
    except ValueError:
        return False
    if algorithm != ALGORITHM:
        return False
    try:
        rounds = int(iterations)
    except ValueError:
        return False
    return hmac.compare_digest(_derive(password, salt, rounds), expected)


def _derive(password: str, salt: str, iterations: int) -> str:
    return hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        bytes.fromhex(salt),
        iterations,
    ).hex()


__all__ = ["hash_password", "verify_password"]
