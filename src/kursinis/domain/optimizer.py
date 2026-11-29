"""Maršruto optimizavimo branduolys.

Realizuotas artimiausio kaimyno (nearest neighbour) algoritmas, kaip
numatyta I etapo projektavimo dokumente. Heuristika negarantuoja
globalaus optimumo, todėl rezultatas visada lyginamas su pradiniu
maršrutu – žr. :func:`select_best_route`.

Kad maršrutas būtų generuojamas **iš naujo kiekvieną kartą**, o ne visada
tas pats, papildomai naudojama:

* :func:`random_initial_route` – atsitiktinė pradinė (palyginimo) seka,
* :func:`randomized_nearest_neighbor_route` – artimiausias kaimynas, kuris
  iš kelių artimiausių kandidatų renkasi atsitiktinai,
* :func:`two_opt` – 2-opt pagerinimas (atvirkštinių atkarpų tikrinimas),
* :func:`move_stop` – vienos stotelės perkėlimas rankiniam redagavimui.
"""

from __future__ import annotations

import random
from collections.abc import Iterable, Mapping, Sequence
from itertools import pairwise

from .errors import InvalidInitialRouteError
from .models import WAREHOUSE_KEY, DistanceMatrix, Route, RouteStep


def route_breakdown(
    sequence: Iterable[str],
    matrix: DistanceMatrix,
    unload_minutes: int,
    deliveries_per_address: Mapping[str, int] | None = None,
) -> list[RouteStep]:
    """Maršrutas atkarpa po atkarpos: kelionė, iškrovimas ir kaupiamasis laikas.

    Kiekviena atkarpa rodo kelionę nuo ankstesnės stotelės, iškrovimą
    pasiektoje stotelėje ir laiką nuo išvažiavimo iš sandėlio. Iškrovimas
    skaičiuojamas už kiekvieną tame adrese esantį užsakymą
    (``deliveries_per_address``), sandėliui – neskaičiuojamas. Paskutinė
    atkarpa grąžina į sandėlį, todėl jos ``total_minutes`` yra bendra
    maršruto trukmė (žr. :func:`route_minutes`).
    """
    stops = list(sequence)
    if len(stops) < 2:
        return []

    steps: list[RouteStep] = []
    total = 0
    for index, (source, target) in enumerate(pairwise(stops), start=1):
        travel = matrix.minutes(source, target)
        unload = 0
        if target != WAREHOUSE_KEY:
            unload = unload_minutes * (deliveries_per_address or {}).get(target, 1)
        total += travel + unload
        steps.append(
            RouteStep(
                index=index,
                address=target,
                travel_minutes=travel,
                unload_minutes=unload,
                total_minutes=total,
            )
        )
    return steps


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
    steps = route_breakdown(
        sequence, matrix, unload_minutes, deliveries_per_address
    )
    return steps[-1].total_minutes if steps else 0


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


def select_best_route(
    initial: tuple[str, ...],
    candidates: Iterable[tuple[str, ...]],
    matrix: DistanceMatrix,
    unload_minutes: int,
    deliveries_per_address: Mapping[str, int] | None = None,
    avoid_sequence: Sequence[str] | None = None,
) -> Route:
    """Pasirenka pigiausią kandidatą pagal 2-ąją verslo taisyklę.

    Tai **vienintelė** vieta, kurioje realizuota taisyklė „rezultatas neturi
    būti ilgesnis už pradinį maršrutą“:

    * geriausias kandidatas trumpesnis už pradinę seką → grąžinamas jis,
      ``improved=True``;
    * kandidatas ilgesnis **arba tokio pat ilgio** → grąžinama pradinė seka,
      ``improved=False`` (heuristika negarantuoja globalaus optimumo, todėl
      prastesnio ar lygiaverčio rezultato priimti negalima).

    ``avoid_sequence`` leidžia prašyti kito sprendinio nei ankstesnis
    (sąsajos mygtukas „Generuoti iš naujo“) – jis atmetamas, jei yra iš ko
    rinktis.
    """
    initial_total = route_minutes(
        initial, matrix, unload_minutes, deliveries_per_address
    )
    scored = sorted(
        (
            (
                route_minutes(
                    sequence, matrix, unload_minutes, deliveries_per_address
                ),
                sequence,
            )
            for sequence in candidates
        ),
        key=lambda item: item[0],
    )

    if avoid_sequence is not None:
        avoided = tuple(avoid_sequence)
        different = [item for item in scored if item[1] != avoided]
        if different:
            scored = different

    if not scored:
        return Route(sequence=initial, total_minutes=initial_total, improved=False)

    best_minutes, best = scored[0]
    if best_minutes < initial_total:
        return Route(sequence=best, total_minutes=best_minutes, improved=True)

    return Route(sequence=initial, total_minutes=initial_total, improved=False)


def select_route(
    initial: tuple[str, ...],
    optimized: tuple[str, ...],
    matrix: DistanceMatrix,
    unload_minutes: int,
    deliveries_per_address: Mapping[str, int] | None = None,
) -> Route:
    """Tas pats sprendimas vienam kandidatui (žr. :func:`select_best_route`)."""
    return select_best_route(
        initial,
        [optimized],
        matrix,
        unload_minutes,
        deliveries_per_address,
    )


def random_initial_route(
    addresses: Iterable[str],
    rng: random.Random | None = None,
) -> tuple[str, ...]:
    """Atsitiktinė pradinė seka – visi adresai, bet atsitiktine tvarka.

    Naudojama, kai pradinis maršrutas nenurodytas: bazė tada nėra ta pati
    kiekvieną kartą, todėl ir rezultatas „atsinaujina“. Perdavus
    :class:`random.Random` su sėkla, seka atkuriama.
    """
    stops = list(addresses)
    (rng or random).shuffle(stops)
    return (WAREHOUSE_KEY, *stops, WAREHOUSE_KEY)


def randomized_nearest_neighbor_route(
    addresses: Iterable[str],
    matrix: DistanceMatrix,
    rng: random.Random | None = None,
    candidates: int = 3,
) -> tuple[str, ...]:
    """Artimiausias kaimynas, renkantis iš kelių artimiausių kandidatų.

    Vietoje griežto minimumo imami ``candidates`` artimiausi neaplankyti
    taškai ir vienas jų parenkamas atsitiktinai. Taip gaunami skirtingi
    paleidimai, iš kurių :func:`two_opt` išrenka geriausią.
    """
    generator = rng or random
    remaining = list(dict.fromkeys(addresses))
    limit = max(1, candidates)
    sequence = [WAREHOUSE_KEY]
    current = WAREHOUSE_KEY

    while remaining:
        cheapest: list[tuple[int, str]] = []
        for candidate in remaining:
            minutes = matrix.minutes(current, candidate)
            if len(cheapest) < limit:
                cheapest.append((minutes, candidate))
                cheapest.sort()
            elif minutes < cheapest[-1][0]:
                cheapest[-1] = (minutes, candidate)
                cheapest.sort()
        chosen = cheapest[0][1] if len(cheapest) == 1 else generator.choice(cheapest)[1]
        sequence.append(chosen)
        remaining.remove(chosen)
        current = chosen

    sequence.append(WAREHOUSE_KEY)
    return tuple(sequence)


def two_opt(
    sequence: Iterable[str],
    matrix: DistanceMatrix,
    max_passes: int | None = None,
) -> tuple[str, ...]:
    """2-opt pagerinimas: atvirkštinės atkarpos, trumpinančios maršrutą.

    Maršrutas prasideda ir baigiasi sandėlyje, todėl atkarpų apvertimas
    niekada nekeičia pirmos ir paskutinės stotelės. Kiekviename žingsnyje
    priimamas pirmas trumpinantis pakeitimas; žingsnių skaičius ribojamas,
    kad dideli maršrutai liktų greiti (žr. 4 skyriaus našumo kriterijų).
    """
    stops = list(sequence)[1:-1]
    if len(stops) < 3:
        return tuple(sequence)

    points = [WAREHOUSE_KEY, *stops]
    size = len(points)
    cost = [
        [matrix.minutes(points[i], points[j]) for j in range(size)]
        for i in range(size)
    ]
    order = list(range(size))

    if max_passes is None:
        max_passes = max(2, min(50, 4000 // size))

    passes = 0
    changed = True
    while changed and passes < max_passes:
        changed = False
        passes += 1
        for i in range(1, size - 1):
            previous = order[i - 1]
            current = order[i]
            row_previous = cost[previous]
            row_current = cost[current]
            base = row_previous[current]
            for j in range(i + 1, size):
                later = order[j]
                following = order[j + 1] if j + 1 < size else order[0]
                if row_previous[later] + row_current[following] < base + cost[later][following]:
                    order[i : j + 1] = reversed(order[i : j + 1])
                    changed = True
                    break

    return (WAREHOUSE_KEY, *[points[index] for index in order[1:]], WAREHOUSE_KEY)


def move_stop(sequence: Sequence[str], index: int, delta: int) -> tuple[str, ...]:
    """Perkelia vieną stotelę per ``delta`` pozicijų rankiniam redagavimui.

    ``index`` – stotelės numeris sekoje (1 = pirmoji po sandėlio).
    Sandėlis (pirmas ir paskutinis elementas) nejudinamas; perkėlimas už
    maršruto ribų tiesiog nieko nekeičia.
    """
    stops = list(sequence)
    last_stop = len(stops) - 2
    if delta == 0 or last_stop < 1 or index < 1 or index > last_stop:
        return tuple(stops)

    target = index + delta
    if target < 1 or target > last_stop:
        return tuple(stops)

    stops[index], stops[target] = stops[target], stops[index]
    return tuple(stops)
