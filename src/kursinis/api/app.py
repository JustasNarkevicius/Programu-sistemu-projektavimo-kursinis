"""FastAPI aplikacija: maršrutų optimizavimo API.

Paleidimas:
    uv run python -m kursinis.api.app        (arba `uv run kursinis-api`)
    uv run uvicorn kursinis.api.app:app
"""

from __future__ import annotations

import logging
import os
import sqlite3
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Annotated

from fastapi import Depends, FastAPI

from ..infrastructure.duomenu_baze import connect, ensure_schema, has_users
from .deps import get_connection, get_settings
from .errors import register_exception_handlers
from .routers import auth, clients, orders, routes
from .schemas import HealthResponse
from .settings import AppSettings

LOGGER = logging.getLogger("kursinis.api")

DESCRIPTION = """
Maršrutų optimizavimo API (III etapas).

* Prisijungimas: `POST /auth/login` → JWT. Visos kitos užklausos siunčia
  `Authorization: Bearer <token>`.
* `client_id` imamas **tik** iš žetono, todėl vienas klientas negali pasiekti
  kito kliento duomenų net nurodęs jo identifikatorių.
* Rolės: `dispatcher` (generuoja, redaguoja, keičia nustatymus) ir
  `courier` (tik skaito).
* Būsena laikoma SQLite duomenų bazėje, o ne procese, todėl bet kuris API
  procesas gali aptarnauti bet kurią užklausą.
"""


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    settings: AppSettings = app.state.settings
    connection = connect(settings.database_path)
    try:
        ensure_schema(connection)
        if not has_users(connection):
            LOGGER.warning(
                "Duomenų bazėje nėra naudotojų. Užpildykite ją: "
                "uv run python tools/seed_db.py"
            )
    finally:
        connection.close()

    if settings.uses_default_secret:
        LOGGER.warning(
            "Naudojamas numatytasis JWT raktas. Produkcijoje nustatykite "
            "KURSINIS_JWT_SECRET."
        )
    yield


def create_app(settings: AppSettings | None = None) -> FastAPI:
    resolved = settings or AppSettings.from_env()
    app = FastAPI(
        title="Užsakymų pristatymų maršrutų optimizavimo API",
        description=DESCRIPTION,
        version="0.2.0",
        lifespan=lifespan,
    )
    app.state.settings = resolved
    register_exception_handlers(app)

    app.include_router(auth.router)
    app.include_router(orders.router)
    app.include_router(routes.router)
    app.include_router(clients.router)

    @app.get("/health", response_model=HealthResponse, tags=["Sistema"])
    def health(
        settings: Annotated[AppSettings, Depends(get_settings)],
        connection: Annotated[sqlite3.Connection, Depends(get_connection)],
    ) -> HealthResponse:
        clients = connection.execute("SELECT COUNT(*) AS total FROM clients")
        users = connection.execute("SELECT COUNT(*) AS total FROM users")
        return HealthResponse(
            status="ok",
            database=str(settings.database_path),
            clients=int(clients.fetchone()["total"]),
            users=int(users.fetchone()["total"]),
        )

    return app


app = create_app()


def main() -> None:
    import uvicorn

    uvicorn.run(
        "kursinis.api.app:app",
        host=os.environ.get("KURSINIS_HOST", "127.0.0.1"),
        port=int(os.environ.get("KURSINIS_PORT", "8000")),
        reload=False,
    )


if __name__ == "__main__":
    main()


__all__ = ["app", "create_app", "main"]
