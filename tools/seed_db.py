"""Užpildo SQLite duomenų bazę iš `data/` CSV failų.

Naudojimas:
    uv run python tools/seed_db.py            # sukurti / papildyti
    uv run python tools/seed_db.py --reset    # ištrinti ir sukurti iš naujo
    uv run python tools/seed_db.py --check    # tik patikrinti, nieko nerašyti
"""

from __future__ import annotations

import argparse
import contextlib
import sys
from pathlib import Path

from kursinis.api.settings import AppSettings
from kursinis.domain.models import Role
from kursinis.infrastructure.duomenu_baze import (
    connect,
    demo_email,
    discover_clients,
    ensure_schema,
    seed_database,
)

ROOT = Path(__file__).resolve().parents[1]


def _configure_output_encoding() -> None:
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if reconfigure is not None:
            with contextlib.suppress(ValueError, OSError):
                reconfigure(encoding="utf-8", errors="replace")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="seed_db",
        description="SQLite duomenų bazės užpildymas iš data/ CSV failų.",
    )
    parser.add_argument(
        "--db",
        default=None,
        help="Duomenų bazės failas (numatytasis: KURSINIS_DB arba data/kursinis.db).",
    )
    parser.add_argument(
        "--data",
        default=None,
        help="Katalogas su CSV duomenimis (numatytasis: KURSINIS_DATA arba data).",
    )
    parser.add_argument(
        "--reset",
        action="store_true",
        help="Ištrinti esamus įrašus ir įkelti iš naujo.",
    )
    parser.add_argument(
        "--check",
        action="store_true",
        help="Tik patikrinti, ar duomenų bazė užpildyta (nieko nerašyti).",
    )
    return parser


def main() -> int:
    _configure_output_encoding()
    args = build_parser().parse_args()
    settings = AppSettings.from_env()
    database_path = Path(args.db) if args.db else settings.database_path
    data_root = Path(args.data) if args.data else settings.data_root

    connection = connect(database_path)
    try:
        ensure_schema(connection)

        clients = discover_clients(data_root)
        if not clients:
            print(f"Klaida: kataloge '{data_root}' nerasta nė vieno kliento katalogo.")
            return 1

        if args.check:
            stored = [
                str(row["client_id"])
                for row in connection.execute(
                    "SELECT client_id FROM clients ORDER BY client_id"
                )
            ]
            users = connection.execute("SELECT COUNT(*) AS total FROM users")
            orders = connection.execute("SELECT COUNT(*) AS total FROM orders")
            routes = connection.execute("SELECT COUNT(*) AS total FROM routes")
            print(f"Duomenų bazė: {database_path}")
            print(f"Klientai:     {stored or 'nėra'}")
            print(f"Naudotojai:   {int(users.fetchone()['total'])}")
            print(f"Užsakymai:    {int(orders.fetchone()['total'])}")
            print(f"Maršrutai:    {int(routes.fetchone()['total'])}")
            missing = sorted(set(clients) - set(stored))
            if missing:
                print(f"Trūksta klientų: {missing}")
                return 1
            return 0

        report = seed_database(
            connection,
            data_root,
            settings.demo_password,
            reset=args.reset,
        )
        print(f"Duomenų bazė: {database_path}")
        print(f"Klientai:     {report.clients}")
        print(f"Nauji naudotojai: {report.users}, užsakymai: {report.orders}")
        print(
            "Prisijungimo duomenys (slaptažodis bendras, imamas iš "
            "KURSINIS_DEMO_PASSWORD):"
        )
        for client_id in report.clients:
            for role in Role:
                print(f"  {demo_email(client_id, role):32} {role}")
    finally:
        connection.close()

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
