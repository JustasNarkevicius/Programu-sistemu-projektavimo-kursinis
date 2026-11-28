"""Maršruto optimizavimo branduolys.

Realizuotas artimiausio kaimyno (nearest neighbour) algoritmas, kaip
numatyta I etapo projektavimo dokumente. Heuristika negarantuoja
globalaus optimumo, todėl rezultatas visada lyginamas su pradiniu
maršrutu – žr. :func:`select_route`.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping

from .errors import InvalidInitialRouteError
from .models import WAREHOUSE_KEY, DistanceMatrix, Route


def route_minutes(
    sequence: Iterable[str],
    matrix: DistanceMatrix,
    unload_minutes: int,
    deliveries_per_address: Mapping[str, int] | None = None,
) -> int:
    """Bendra maršruto trukmė minutėmis.

    Trukmė = kelionės laikas tarp gretimų taškų + iškrovimas kiekviename
    pristatymo taške. Sandėlis nėra pristatymo taškas, todėl iškrovimas
    jam neskaičiuojamas. Kiekvienas adresas aplankomas vieną kartą, tačiau
    iškrovimas skaičiuojamas už kiekvieną tame adrese esantį užsakymą
    (``deliveries_per_address``).
    """
    stops = list(sequence)
    if len(stops) < 2:
        return 0

    travel = sum(
        matrix.minutes(source, target)
        for source, target in zip(stops, stops[1:])
    )

    unload = 0
    for address in stops:
        if address == WAREHOUSE_KEY:
            continue
        unload += unload_minutes * (deliveries_per_address or {}).get(address, 1)

    return travel + unload


def nearest_neighbor_route(
    addresses: Iterable[str],
    matrix: DistanceMatrix,
) -> tuple[str, ...]:
    """Artimiausio kaimyno seka: sandėlis -> ... -> sandėlis.

    Lygių kelionės laikų atveju pasirenkamas abėcėlės tvarka pirmesnis
    adresas, kad rezultatas būtų deterministinis.
    """
    unvisited = set(addresses)
    sequence = [WAREHOUSE_KEY]
    current = WAREHOUSE_KEY

    while unvisited:
        next_stop = min(
            unvisited,
            key=lambda candidate: (matrix.minutes(current, candidate), candidate),
        )
        sequence.append(next_stop)
        unvisited.remove(next_stop)
        current = next_stop

    sequence.append(WAREHOUSE_KEY)
    return tuple(sequence)


def initial_route(addresses: Iterable[str]) -> tuple[str, ...]:
    """Pradinis (neoptimizuotas) maršrutas – užsakymų įvedimo tvarka."""
    return (WAREHOUSE_KEY, *addresses, WAREHOUSE_KEY)


def validate_initial_route(
    sequence: tuple[str, ...],
    addresses: Iterable[str],
) -> tuple[str, ...]:
    """Patikrina, ar pradinis maršrutas yra tų pačių adresų S...S permutacija."""
    expected = set(addresses)
    inner = list(sequence)

    if len(inner) < 2 or inner[0] != WAREHOUSE_KEY or inner[-1] != WAREHOUSE_KEY:
        raise InvalidInitialRouteError(
            f"maršrutas turi prasidėti ir pasibaigti sandėliu '{WAREHOUSE_KEY}'."
        )

    stops = inner[1:-1]
    if len(stops) != len(set(stops)):
        raise InvalidInitialRouteError(
            "kiekvienas adresas maršrute gali būti aplankytas tik vieną kartą."
        )

    if set(stops) != expected:
        missing = sorted(expected - set(stops))
        extra = sorted(set(stops) - expected)
        details = []
        if missing:
            details.append(_summarise("trūksta adresų", missing))
        if extra:
            details.append(_summarise("nereikalingi adresai", extra))
        raise InvalidInitialRouteError(
            "adresai neatitinka užsakymų (" + "; ".join(details) + ")."
        )

    return tuple(inner)


def _summarise(label: str, items: list[str], limit: int = 3) -> str:
    """Sutrumpina ilgą adresų sąrašą, kad pranešimas liktų įskaitomas."""
    if len(items) <= limit:
        return f"{label}: {items}"
    shown = items[:limit]
    return f"{label} ({len(items)}): {shown} ir kiti"


def select_route(
    initial: tuple[str, ...],
    optimized: tuple[str, ...],
    matrix: DistanceMatrix,
    unload_minutes: int,
    deliveries_per_address: Mapping[str, int] | None = None,
) -> Route:
    """Pasirenka galutinį maršrutą pagal verslo taisyklę.

    Jei artimiausio kaimyno rezultatas ilgesnis **arba tokio pat ilgio**
    kaip pradinis, grąžinamas pradinis maršrutas su ``improved=False``:
    heuristika negarantuoja globalaus optimumo, todėl prastesnio rezultato
    priimti negalima.
    """
    initial_total = route_minutes(
        initial, matrix, unload_minutes, deliveries_per_address
    )
    optimized_total = route_minutes(
        optimized, matrix, unload_minutes, deliveries_per_address
    )

    if optimized_total < initial_total:
        return Route(sequence=optimized, total_minutes=optimized_total, improved=True)

    return Route(sequence=initial, total_minutes=initial_total, improved=False)
