"""SQLite repozitorijos.

Izoliacija užtikrinama pačiu priėjimu: `SqliteClientStore` sukuriamas TIK su
konteksto klientu, o kiekviena SQL užklausa turi `client_id = ?` sąlygą.
Todėl svetimo kliento įrašo negalima nei perskaityti, nei pakeisti net
nurodžius jo identifikatoriaus.
"""

from __future__ import annotations

import json
import sqlite3
from collections.abc import Sequence
from dataclasses import dataclass

from ..domain.errors import ClientDataError, CrossClientAccessError
from ..domain.models import ClientSettings, Order, Role, RouteRecord
from .duomenu_baze import utc_now
from .kliento_duomenys import CLIENT_ID_PATTERN

ROUTE_HISTORY_LIMIT = 20


@dataclass(frozen=True)
class UserRecord:

    email: str
    client_id: str
    role: Role
    password_hash: str


class SqliteUserRepository:

    def __init__(self, connection: sqlite3.Connection) -> None:
        self._connection = connection

    def find(self, email: str) -> UserRecord | None:
        row = self._connection.execute(
            """
            SELECT email, client_id, role, password_hash
            FROM users
            WHERE email = ?
            """,
            (_normalise_email(email),),
        ).fetchone()
        if row is None:
            return None
        return UserRecord(
            email=str(row["email"]),
            client_id=str(row["client_id"]),
            role=Role(str(row["role"])),
            password_hash=str(row["password_hash"]),
        )

    def create(
        self,
        *,
        email: str,
        password_hash: str,
        client_id: str,
        role: Role,
    ) -> UserRecord:
        self._connection.execute(
            """
            INSERT INTO users (email, password_hash, client_id, role, created_at)
            VALUES (?, ?, ?, ?, ?)
            """,
            (email, password_hash, client_id, str(role), utc_now()),
        )
        self._connection.commit()
        return UserRecord(
            email=email,
            client_id=client_id,
            role=role,
            password_hash=password_hash,
        )


class SqliteClientStore:

    def __init__(self, connection: sqlite3.Connection, client_id: str) -> None:
        if not CLIENT_ID_PATTERN.match(client_id or ""):
            raise ClientDataError(
                f"Netinkamas kliento identifikatorius '{client_id}': leidžiamos "
                "tik raidės, skaitmenys, '_' ir '-'."
            )
        row = connection.execute(
            "SELECT client_id FROM clients WHERE client_id = ?",
            (client_id,),
        ).fetchone()
        if row is None:
            raise ClientDataError(f"Klientas '{client_id}' duomenų bazėje nerastas.")
        self._connection = connection
        self._client_id = client_id

    @property
    def client_id(self) -> str:
        return self._client_id

    def settings(self) -> ClientSettings:
        row = self._connection.execute(
            """
            SELECT client_id, unload_minutes, default_order_count
            FROM clients
            WHERE client_id = ?
            """,
            (self._client_id,),
        ).fetchone()
        return ClientSettings(
            client_id=str(row["client_id"]),
            unload_minutes=int(row["unload_minutes"]),
            default_order_count=int(row["default_order_count"]),
        )

    def update_settings(
        self,
        *,
        unload_minutes: int | None = None,
        default_order_count: int | None = None,
    ) -> ClientSettings:
        current = self.settings()
        new_unload = current.unload_minutes if unload_minutes is None else unload_minutes
        new_count = (
            current.default_order_count
            if default_order_count is None
            else default_order_count
        )
        if new_unload < 0:
            raise ClientDataError("Iškrovimo trukmė negali būti neigiama.")
        if new_count < 1:
            raise ClientDataError("Užsakymų skaičius turi būti bent 1.")

        self._connection.execute(
            """
            UPDATE clients
            SET unload_minutes = ?, default_order_count = ?
            WHERE client_id = ?
            """,
            (new_unload, new_count, self._client_id),
        )
        self._connection.commit()
        return ClientSettings(
            client_id=self._client_id,
            unload_minutes=new_unload,
            default_order_count=new_count,
        )

    def list_orders(self) -> list[Order]:
        rows = self._connection.execute(
            """
            SELECT order_id, address
            FROM orders
            WHERE client_id = ?
            ORDER BY position, order_id
            """,
            (self._client_id,),
        ).fetchall()
        return [
            Order(
                order_id=str(row["order_id"]),
                address=str(row["address"]),
                client_id=self._client_id,
            )
            for row in rows
        ]

    def replace_orders(self, orders: Sequence[Order]) -> list[Order]:
        for order in orders:
            self._assert_owned(order)

        self._connection.execute(
            "DELETE FROM orders WHERE client_id = ?",
            (self._client_id,),
        )
        for position, order in enumerate(orders):
            self._connection.execute(
                """
                INSERT INTO orders (client_id, order_id, address, position)
                VALUES (?, ?, ?, ?)
                """,
                (self._client_id, order.order_id, order.address, position),
            )
        self._connection.commit()
        return self.list_orders()

    def list_routes(self, limit: int = ROUTE_HISTORY_LIMIT) -> list[RouteRecord]:
        rows = self._connection.execute(
            """
            SELECT *
            FROM routes
            WHERE client_id = ?
            ORDER BY route_id DESC
            LIMIT ?
            """,
            (self._client_id, max(1, limit)),
        ).fetchall()
        return [_to_record(row) for row in rows]

    def get_route(self, route_id: int) -> RouteRecord | None:
        row = self._connection.execute(
            """
            SELECT *
            FROM routes
            WHERE route_id = ? AND client_id = ?
            """,
            (route_id, self._client_id),
        ).fetchone()
        return None if row is None else _to_record(row)

    def add_route(
        self,
        *,
        sequence: Sequence[str],
        total_minutes: int,
        improved: bool,
        created_by: str,
        seed: int | None = None,
        initial_sequence: Sequence[str] = (),
    ) -> RouteRecord:
        cursor = self._connection.execute(
            """
            INSERT INTO routes (client_id, sequence, initial_sequence,
                                total_minutes, improved, seed, created_by,
                                created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                self._client_id,
                _dump(sequence),
                _dump(initial_sequence),
                total_minutes,
                int(improved),
                seed,
                created_by,
                utc_now(),
            ),
        )
        self._connection.commit()
        return RouteRecord(
            route_id=int(cursor.lastrowid or 0),
            client_id=self._client_id,
            sequence=tuple(sequence),
            total_minutes=total_minutes,
            improved=improved,
            created_by=created_by,
            created_at=utc_now(),
            seed=seed,
            initial_sequence=tuple(initial_sequence),
        )

    def update_route(
        self,
        route_id: int,
        *,
        sequence: Sequence[str],
        total_minutes: int,
        improved: bool,
        created_by: str,
    ) -> RouteRecord | None:
        existing = self.get_route(route_id)
        if existing is None:
            return None

        self._connection.execute(
            """
            UPDATE routes
            SET sequence = ?, total_minutes = ?, improved = ?, created_by = ?
            WHERE route_id = ? AND client_id = ?
            """,
            (
                _dump(sequence),
                total_minutes,
                int(improved),
                created_by,
                route_id,
                self._client_id,
            ),
        )
        self._connection.commit()
        return self.get_route(route_id)

    def _assert_owned(self, order: Order) -> Order:
        if order.client_id != self._client_id:
            raise CrossClientAccessError(order.client_id, self._client_id)
        return order


def _to_record(row: sqlite3.Row) -> RouteRecord:
    return RouteRecord(
        route_id=int(row["route_id"]),
        client_id=str(row["client_id"]),
        sequence=tuple(json.loads(row["sequence"])),
        total_minutes=int(row["total_minutes"]),
        improved=bool(row["improved"]),
        created_by=str(row["created_by"]),
        created_at=str(row["created_at"]),
        seed=None if row["seed"] is None else int(row["seed"]),
        initial_sequence=tuple(json.loads(row["initial_sequence"])),
    )


def _dump(sequence: Sequence[str]) -> str:
    return json.dumps(list(sequence), ensure_ascii=False)


def _normalise_email(email: str) -> str:
    return (email or "").strip().lower()


__all__ = ["SqliteClientStore", "SqliteUserRepository", "UserRecord"]
