"""Komandinės eilutės sąsaja.

Sąsaja tik nuskaito argumentus ir atspausdina rezultatą – jokių verslo
taisyklių čia nėra.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from ..application.marsruto_servisas import RoutingService
from ..domain.errors import RouteError
from ..domain.models import Route
from ..infrastructure.kliento_duomenys import ClientScopedRepository


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="kursinis",
        description="Užsakymų pristatymų maršrutų optimizavimas.",
    )
    parser.add_argument(
        "--client",
        required=True,
        help="Kliento identifikatorius (pvz. client_a).",
    )
    parser.add_argument(
        "--data",
        default="data",
        help=(
            "Katalogas su bendra kelionės laikų matrica (travel_times.csv) ir "
            "klientų užsakymais (numatytasis: data)."
        ),
    )
    parser.add_argument(
        "--unload",
        type=int,
        default=5,
        help="Iškrovimo trukmė vienam užsakymui minutėmis (numatytasis: 5).",
    )
    parser.add_argument(
        "--initial-route",
        default=None,
        help="Pradinis maršrutas, pvz. 'C,A,B'. Nenurodžius – užsakymų įvedimo tvarka.",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Rezultatą išvesti JSON formatu.",
    )
    return parser


def _parse_initial_route(value: str | None) -> tuple[str, ...] | None:
    if value is None:
        return None
    stops = [part.strip() for part in value.split(",") if part.strip()]
    return ("S", *stops, "S")


def _format_route(route: Route) -> str:
    return " -> ".join(route.sequence)


def run(args: argparse.Namespace) -> int:
    repository = ClientScopedRepository(args.client, Path(args.data))
    service = RoutingService(unload_minutes=args.unload)

    orders = repository.load_orders()
    matrix = repository.load_matrix()
    initial_sequence = _parse_initial_route(args.initial_route)

    initial = initial_sequence or ("S", *[order.address for order in orders], "S")
    initial_minutes = service.route_minutes(orders, matrix, initial)

    route = service.optimize(
        client_id=args.client,
        orders=orders,
        matrix=matrix,
        initial_sequence=initial_sequence,
    )

    if args.json:
        print(
            json.dumps(
                {
                    "client_id": args.client,
                    "orders": len(orders),
                    "initial_route": list(initial),
                    "initial_minutes": initial_minutes,
                    "optimized_route": list(route.sequence),
                    "optimized_minutes": route.total_minutes,
                    "improved": route.improved,
                    "saved_minutes": initial_minutes - route.total_minutes,
                },
                ensure_ascii=False,
                indent=2,
            )
        )
        return 0

    print(f"Klientas:        {args.client}")
    print(f"Užsakymų:        {len(orders)} (iškrovimas {args.unload} min / užsakymas)")
    print(f"Pradinis:        {_format_route(Route(tuple(initial), initial_minutes, False)):35} {initial_minutes:>4} min")
    print(f"Optimizuotas:    {_format_route(route):35} {route.total_minutes:>4} min")

    if route.improved:
        print(f"Sutaupyta:       {initial_minutes - route.total_minutes} min")
    else:
        print(
            "Sutaupyta:       0 min (artimiausio kaimyno maršrutas ne geresnis "
            "už pradinį – grąžintas pradinis)"
        )

    return 0


def _configure_output_encoding() -> None:
    """Užtikrina lietuviškų simbolių išvestį ir Windows konsolėje."""
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if reconfigure is not None:
            try:
                reconfigure(encoding="utf-8", errors="replace")
            except (ValueError, OSError):
                pass


def main(argv: list[str] | None = None) -> int:
    _configure_output_encoding()
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return run(args)
    except RouteError as error:
        print(f"Klaida: {error}", file=sys.stderr)
        return 1
