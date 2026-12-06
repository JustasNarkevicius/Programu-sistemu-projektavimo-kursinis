"""SQLite duomenų saugykla: schema ir užpildymas iš CSV failų."""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

from ..domain.models import Role
from .csv_duomenys import ORDERS_FILE, read_orders
from .kliento_duomenys import CLIENT_ID_PATTERN

DEFAULT_DATABASE_PATH = Path("data") / "kursinis.db"

SCHEMA = """
CREATE TABLE IF NOT EXISTS clients (
    client_id           TEXT PRIMARY KEY,
    unload_minutes      INTEGER NOT NULL CHECK (unload_minutes >= 0),
    default_order_count INTEGER NOT NULL CHECK (default_order_count > 0),
    created_at          TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS users (
    email         TEXT PRIMARY KEY,
    password_hash TEXT NOT NULL,
    client_id     TEXT NOT NULL REFERENCES clients(client_id) ON DELETE CASCADE,
    role          TEXT NOT NULL CHECK (role IN ('dispatcher', 'courier')),
    created_at    TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS orders (
    client_id TEXT NOT NULL REFERENCES clients(client_id) ON DELETE CASCADE,
    order_id  TEXT NOT NULL,
    address   TEXT NOT NULL,
    position  INTEGER NOT NULL,
    PRIMARY KEY (client_id, order_id)
);

CREATE TABLE IF NOT EXISTS routes (
    route_id         INTEGER PRIMARY KEY AUTOINCREMENT,
    client_id        TEXT NOT NULL REFERENCES clients(client_id) ON DELETE CASCADE,
    sequence         TEXT NOT NULL,
    initial_sequence TEXT NOT NULL DEFAULT '[]',
    total_minutes    INTEGER NOT NULL CHECK (total_minutes >= 0),
    improved         INTEGER NOT NULL CHECK (improved IN (0, 1)),
    seed             INTEGER,
    created_by       TEXT NOT NULL,
    created_at       TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS routes_by_client
    ON routes (client_id, created_at DESC);
"""

TABLES = ("clients", "users", "orders", "routes")

DEMO_UNLOAD_MINUTES = 5
DEMO_ORDER_COUNT = 12


@dataclass(frozen=True)
class SeedReport:

    clients: list[str]
    users: int
    orders: int


def utc_now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


def connect(database_path: Path | str = DEFAULT_DATABASE_PATH) -> sqlite3.Connection:
    path = Path(database_path)
    if path.parent and str(path.parent) not in ("", "."):
        path.parent.mkdir(parents=True, exist_ok=True)

    connection = sqlite3.connect(path)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    return connection


def ensure_schema(connection: sqlite3.Connection) -> None:
    connection.executescript(SCHEMA)
    connection.commit()


def has_users(connection: sqlite3.Connection) -> bool:
    row = connection.execute("SELECT COUNT(*) AS total FROM users").fetchone()
    return bool(row["total"])


def discover_clients(data_root: Path | str) -> list[str]:
    root = Path(data_root)
    if not root.is_dir():
        return []
    found = []
    for entry in sorted(root.iterdir()):
        if not entry.is_dir() or not CLIENT_ID_PATTERN.match(entry.name):
            continue
        if (entry / ORDERS_FILE).is_file():
            found.append(entry.name)
    return found


def demo_email(client_id: str, role: Role) -> str:
    mailbox = "dispatcher" if role is Role.DISPATCHER else "kurjeris"
    return f"{mailbox}@{client_id}.lt"


def seed_database(
    connection: sqlite3.Connection,
    data_root: Path | str = "data",
    demo_password: str = "slaptazodis123",
    *,
    reset: bool = False,
) -> SeedReport:
    """Užpildo duomenų bazę klientais, naudotojais ir užsakymais iš CSV."""

    from .slaptazodziai import hash_password
    from .sqlite_repozitorija import SqliteUserRepository

    ensure_schema(connection)
    if reset:
        clear_database(connection)

    root = Path(data_root)
    now = utc_now()
    clients = discover_clients(root)
    users = 0
    orders = 0

    for client_id in clients:
        connection.execute(
            """
            INSERT INTO clients (client_id, unload_minutes, default_order_count,
                                 created_at)
            VALUES (?, ?, ?, ?)
            ON CONFLICT (client_id) DO NOTHING
            """,
            (client_id, DEMO_UNLOAD_MINUTES, DEMO_ORDER_COUNT, now),
        )

        loaded = read_orders(root / client_id / ORDERS_FILE)
        for position, order in enumerate(loaded):
            connection.execute(
                """
                INSERT INTO orders (client_id, order_id, address, position)
                VALUES (?, ?, ?, ?)
                ON CONFLICT (client_id, order_id) DO UPDATE SET
                    address = excluded.address,
                    position = excluded.position
                """,
                (client_id, order.order_id, order.address, position),
            )
        orders += len(loaded)

        repository = SqliteUserRepository(connection)
        for role in Role:
            email = demo_email(client_id, role)
            if repository.find(email) is not None:
                continue
            repository.create(
                email=email,
                password_hash=hash_password(demo_password),
                client_id=client_id,
                role=role,
            )
            users += 1

    connection.commit()
    return SeedReport(clients=clients, users=users, orders=orders)


def clear_database(connection: sqlite3.Connection) -> None:
    for table in ("routes", "orders", "users", "clients"):
        connection.execute(f"DELETE FROM {table}")  # noqa: S608 – fiksuoti vardai
    connection.execute("DELETE FROM sqlite_sequence WHERE name = 'routes'")
    connection.commit()


__all__ = [
    "DEFAULT_DATABASE_PATH",
    "SCHEMA",
    "SeedReport",
    "clear_database",
    "connect",
    "demo_email",
    "discover_clients",
    "ensure_schema",
    "has_users",
    "seed_database",
    "utc_now",
]
