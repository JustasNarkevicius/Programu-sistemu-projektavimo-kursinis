"""Komandinės eilutės sąsaja.

Sąsaja tik nuskaito argumentus ir atspausdina rezultatą – jokių verslo
taisyklių čia nėra.
"""

from __future__ import annotations

import argparse
import contextlib
import json
import random
import sys
from dataclasses import asdict
from pathlib import Path

from ..application.marsruto_servisas import RoutingService
from ..application.uzsakymu_generatorius import OrderGenerator
from ..domain.errors import InvalidInitialRouteError, InvalidRouteError, RouteError
from ..domain.models import WAREHOUSE_KEY
from ..domain.optimizer import initial_route, random_initial_route
from ..infrastructure.kliento_duomenys import ClientScopedRepository
from ..infrastructure.uzsakymu_biblioteka import OrderLibrary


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
            "Katalogas su bendra kelionės laikų matrica (travel_times.csv), "
            "užsakymų biblioteka (orders_library.csv) ir klientų užsakymais "
            "(numatytasis: data)."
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
        help=(
            "Pradinis maršrutas, pvz. 'C,A,B'. Nenurodžius – seka imama pagal "
            "--initial-order."
        ),
    )
    parser.add_argument(
        "--initial-order",
        choices=("random", "csv"),
        default="random",
        help=(
            "Kaip sudaryti pradinę seką, kai --initial-route nenurodytas: "
            "'random' – atsitiktinė tvarka (numatytoji), 'csv' – užsakymų "
            "įvedimo tvarka (pakartojama lyginimo bazinė linija)."
        ),
    )
    parser.add_argument(
        "--final-route",
        default=None,
        help=(
            "Rankiniu būdu suredaguotas galutinis maršrutas, pvz. 'C,A,B'. "
            "Pakeičia algoritmo rezultatą."
        ),
    )
    parser.add_argument(
        "--generate",
        type=int,
        default=None,
        metavar="N",
        help=(
            "Generuoti N atsitiktinių užsakymų iš bibliotekos "
            "(orders_library.csv) vietoje kliento orders.csv."
        ),
    )
    parser.add_argument(
        "--seed",
        type=int,
        default=None,
        help="Atsitiktinumo sėkla – leidžia atkartoti generavimą.",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Rezultatą išvesti JSON formatu.",
    )
    parser.add_argument(
        "--steps",
        action="store_true",
        help=(
            "Papildomai atspausdinti maršruto suskaidymą: kelionę, iškrovimą ir "
            "kaupiamąjį laiką prie kiekvienos stotelės."
        ),
    )
    return parser


def _parse_route(value: str) -> tuple[str, ...]:
    stops = [part.strip() for part in value.split(",") if part.strip()]
    return (WAREHOUSE_KEY, *stops, WAREHOUSE_KEY)


def _format_route(sequence: tuple[str, ...]) -> str:
    return " -> ".join(sequence)


def _reason(error: InvalidInitialRouteError) -> str:
    """Nuima „pradinis“ iš klaidos teksto – kalbama apie galutinį maršrutą."""
    return str(error).removeprefix("Neteisingas pradinis maršrutas: ")


def load_orders(args: argparse.Namespace) -> list:
    """Užsakymai iš CSV arba – su ``--generate`` – iš didelės bibliotekos."""
    data_root = Path(args.data)
    if args.generate is not None:
        library = OrderLibrary(data_root)
        return OrderGenerator(library).generate(
            args.client, args.generate, seed=args.seed
        ).orders

    return ClientScopedRepository(args.client, data_root).load_orders()


def run(args: argparse.Namespace) -> int:
    data_root = Path(args.data)
    repository = ClientScopedRepository(args.client, data_root)
    matrix = repository.load_matrix()
    orders = load_orders(args)

    service = RoutingService(unload_minutes=args.unload)
    addresses = service.delivery_addresses(orders)

    if args.initial_route is not None:
        initial = _parse_route(args.initial_route)
    elif args.initial_order == "csv":
        initial = initial_route(addresses)
    else:
        initial = random_initial_route(addresses, random.Random(args.seed))

    initial_minutes = service.route_minutes(orders, matrix, initial)
    route = service.optimize(
        client_id=args.client,
        orders=orders,
        matrix=matrix,
        initial_sequence=initial,
        seed=args.seed,
    )

    final_sequence = route.sequence
    if args.final_route is not None:
        try:
            final_sequence = service.validate_route(orders, _parse_route(args.final_route))
        except InvalidInitialRouteError as error:
            raise InvalidRouteError(_reason(error)) from None

    final_minutes = service.route_minutes(orders, matrix, final_sequence)
    steps = service.breakdown(orders, matrix, final_sequence)
    saved = initial_minutes - final_minutes

    if args.json:
        print(
            json.dumps(
                {
                    "client_id": args.client,
                    "orders": len(orders),
                    "seed": args.seed,
                    "initial_order": args.initial_order,
                    "initial_route": list(initial),
                    "initial_minutes": initial_minutes,
                    "algorithm_route": list(route.sequence),
                    "algorithm_minutes": route.total_minutes,
                    "optimized_route": list(final_sequence),
                    "optimized_minutes": final_minutes,
                    "improved": final_minutes < initial_minutes,
                    "manually_edited": args.final_route is not None,
                    "saved_minutes": saved,
                    "steps": [asdict(step) for step in steps],
                },
                ensure_ascii=False,
                indent=2,
            )
        )
        return 0

    print(f"Klientas:        {args.client}")
    print(f"Užsakymų:        {len(orders)} (iškrovimas {args.unload} min / užsakymas)")
    print(
        f"Pradinis:        {_format_route(initial):35} {initial_minutes:>4} min"
    )
    print(
        f"Optimizuotas:    {_format_route(route.sequence):35} "
        f"{route.total_minutes:>4} min"
    )

    if args.final_route is not None:
        print(
            f"Galutinis:       {_format_route(final_sequence):35} "
            f"{final_minutes:>4} min"
        )
        print("Galutinis maršrutas redaguotas rankiniu būdu.")

    if saved > 0:
        print(f"Sutaupyta:       {saved} min")
    elif saved == 0:
        if args.final_route is not None:
            print("Sutaupyta:       0 min (rankinis maršrutas nepagerino pradinio)")
        else:
            print(
                "Sutaupyta:       0 min (artimiausio kaimyno maršrutas ne geresnis "
                "už pradinį – grąžintas pradinis)"
            )
    else:
        print(
            f"Sutaupyta:       {saved} min (rankinis maršrutas ilgesnis už pradinį)"
        )

    if args.steps:
        print()
        _print_steps(orders, steps)

    return 0


def _print_steps(orders: list, steps: list) -> None:
    """Maršruto suskaidymas: kelionė, iškrovimas ir kaupiamasis laikas.

    Rodo, iš ko susideda bendra trukmė – įskaitant iškrovimą už kiekvieną
    to paties adreso užsakymą (vienas aplankymas, keli iškrovimai).
    """
    per_address: dict[str, int] = {}
    for order in orders:
        per_address[order.address] = per_address.get(order.address, 0) + 1

    print(f"{'Nr.':>3}  {'Stotelė':32} {'Kelionė':>8} {'Iškrovimas':>11} "
          f"{'Iš viso':>8}")
    for step in steps:
        address = "SANDĖLIS" if step.is_warehouse else step.address
        deliveries = "" if step.is_warehouse else f" ({per_address[step.address]} užs.)"
        print(
            f"{step.index:>3}  {address + deliveries:32} "
            f"{step.travel_minutes:>8} {step.unload_minutes:>11} "
            f"{step.total_minutes:>8}"
        )


def _configure_output_encoding() -> None:
    """Užtikrina lietuviškų simbolių išvestį ir Windows konsolėje."""
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if reconfigure is not None:
            with contextlib.suppress(ValueError, OSError):
                reconfigure(encoding="utf-8", errors="replace")


def main(argv: list[str] | None = None) -> int:
    _configure_output_encoding()
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return run(args)
    except RouteError as error:
        print(f"Klaida: {error}", file=sys.stderr)
        return 1
