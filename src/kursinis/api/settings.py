"""API konfigūracija: viskas imama iš aplinkos kintamųjų."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from ..infrastructure.duomenu_baze import DEFAULT_DATABASE_PATH

DEFAULT_DATA_ROOT = Path("data")
DEFAULT_JWT_SECRET = "dev-secret-keiskite-produkcijoje-32-baitai"
DEFAULT_TOKEN_TTL_SECONDS = 3600
DEFAULT_DEMO_PASSWORD = "slaptazodis123"
DEFAULT_ISSUER = "kursinis-api"


@dataclass(frozen=True)
class AppSettings:

    database_path: Path = DEFAULT_DATABASE_PATH
    data_root: Path = DEFAULT_DATA_ROOT
    jwt_secret: str = DEFAULT_JWT_SECRET
    token_ttl_seconds: int = DEFAULT_TOKEN_TTL_SECONDS
    issuer: str = DEFAULT_ISSUER
    demo_password: str = DEFAULT_DEMO_PASSWORD

    @property
    def uses_default_secret(self) -> bool:
        return self.jwt_secret == DEFAULT_JWT_SECRET

    @classmethod
    def from_env(cls) -> AppSettings:
        return cls(
            database_path=Path(
                os.environ.get("KURSINIS_DB", str(DEFAULT_DATABASE_PATH))
            ),
            data_root=Path(os.environ.get("KURSINIS_DATA", str(DEFAULT_DATA_ROOT))),
            jwt_secret=os.environ.get("KURSINIS_JWT_SECRET", DEFAULT_JWT_SECRET),
            token_ttl_seconds=int(
                os.environ.get("KURSINIS_TOKEN_TTL", DEFAULT_TOKEN_TTL_SECONDS)
            ),
            issuer=os.environ.get("KURSINIS_ISSUER", DEFAULT_ISSUER),
            demo_password=os.environ.get(
                "KURSINIS_DEMO_PASSWORD", DEFAULT_DEMO_PASSWORD
            ),
        )


__all__ = ["AppSettings"]
