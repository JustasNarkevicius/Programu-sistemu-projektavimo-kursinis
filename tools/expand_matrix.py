"""Bendros kelionės laikų matricos išplėtimas naujais adresais.

Naudojimas (iš projekto šaknies)::

    uv run python tools/expand_matrix.py            # papildyti matricą
    uv run python tools/expand_matrix.py --check    # tik patikrinti

Įrankis į ``data/travel_times.csv`` prideda naujus adresus (Vilniaus
gatves ir Lietuvos miestus), kad užsakymų biblioteka galėtų būti didelė ir
įvairi. Esami porų laikai **nekeičiami** – pavyzdinių klientų rezultatai
(679 → 446 min ir 2172 → 1012 min) lieka tokie patys.

Naujiems adresams:

* kelionės laikas nuo sandėlio parenkamas intervale, atitinkančiame esamus
  duomenis (gatvės 6–42 min, miestai 60–280 min);
* porų laikai parenkami atsitiktinai, bet apribojami kelio per sandėlį
  taisykle ``t(A, B) <= t(A, S) + t(S, B)`` – todėl matrica išlieka pilna ir
  tenkina tą pačią taisyklę, kurią tikrina ``tools/build_shared_matrix.py``;
* generavimas deterministinis (sėkla fiksuota), todėl failas pakartojamas.
"""

from __future__ import annotations

import argparse
import csv
import random
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
OUTPUT = DATA / "travel_times.csv"
WAREHOUSE = "S"
SEED = 2026

#: Naujos Vilniaus gatvės (60). Esami adresai ne kartojami.
NEW_STREETS = (
    "Aguonu g. 5",
    "Apkasu g. 9",
    "Architektu g. 152",
    "Ateities g. 21",
    "Bajoru kel. 14",
    "Baltupio g. 7",
    "Buivydiskiu g. 14",
    "Cekoniu g. 12",
    "Dariaus ir Gireno g. 33",
    "Dilgynes g. 12",
    "Dysnos g. 11",
    "Eisiskiu pl. 47",
    "Erfurto g. 9",
    "Fabijoniskiu g. 3",
    "Filosofu g. 2",
    "Gabijos g. 18",
    "Gelezinio Vilko g. 24",
    "Gelvonu g. 8",
    "Gvazdiku g. 8",
    "Islandijos g. 4",
    "Jaunystes g. 11",
    "Justiniskiu g. 61",
    "Kalvariju g. 129",
    "Kareiviu g. 19",
    "Kedru g. 6",
    "Kernaves g. 6",
    "Krokuvos g. 16",
    "Kudirkos g. 6",
    "Laisves pr. 74",
    "Lazdyneliu g. 22",
    "Liepkalnio g. 40",
    "Lvovo g. 21",
    "Maironio g. 13",
    "Minties g. 2",
    "Naugarduko g. 34",
    "Naujoji g. 15",
    "Olandu g. 31",
    "Pamenkalnio g. 27",
    "Paparciu g. 7",
    "Pelesos g. 12",
    "Perkunkiemio g. 5",
    "Pylimo g. 42",
    "Rinktines g. 5",
    "Rygos g. 26",
    "Seskines g. 14",
    "Sevcenkos g. 16",
    "Simulionio g. 4",
    "Sirvintu g. 3",
    "Svitrigailos g. 11",
    "Tuskulenu g. 22",
    "Ukmerges g. 240",
    "Upes g. 9",
    "Vaidilutes g. 4",
    "Verkiu g. 44",
    "Vienuolio g. 4",
    "Virsuliskiu g. 13",
    "Vivulskio g. 7",
    "Zalgirio g. 88",
    "Zemaitijos g. 9",
    "Zveryno g. 3",
)

#: Nauji Lietuvos miestai (28). Esami miestai ne kartojami.
NEW_TOWNS = (
    "Anyksciai",
    "Birzai",
    "Birstonas",
    "Elektrenai",
    "Gargzdai",
    "Ignalina",
    "Jonava",
    "Jurbarkas",
    "Kaisiadorys",
    "Kedainiai",
    "Kelme",
    "Kretinga",
    "Kupiskis",
    "Lazdijai",
    "Moletai",
    "Neringa",
    "Pakruojis",
    "Prienai",
    "Radviliskis",
    "Raseiniai",
    "Rokiskis",
    "Sakiai",
    "Silale",
    "Silute",
    "Svencionys",
    "Trakai",
    "Varena",
    "Zarasai",
)

#: Laiko nuo sandėlio intervalai, suderinti su esamais duomenimis.
STREET_MINUTES = (6, 42)
TOWN_MINUTES = (60, 280)


def read_times(path: Path) -> dict[frozenset[str], int]:
    """Skaito ``from,to,minutes`` į nesutvarkytų porų žodyną."""
    times: dict[frozenset[str], int] = {}
    with path.open(encoding="utf-8", newline="") as handle:
        for row in csv.DictReader(handle):
            source = row["from"].strip()
            target = row["to"].strip()
            key = frozenset((source, target))
            if len(key) != 2:
                continue
            times[key] = int(row["minutes"])
    return times


def from_warehouse(times: dict[frozenset[str], int]) -> dict[str, int]:
    return {
        point: minutes
        for pair, minutes in times.items()
        if WAREHOUSE in pair
        for point in pair
        if point != WAREHOUSE
    }


def expand(times: dict[frozenset[str], int]) -> tuple[dict[frozenset[str], int], int]:
    """Prideda naujus adresus ir poras; grąžina (laikai, pridėtų adresų skaičius)."""
    rng = random.Random(SEED)
    hub = from_warehouse(times)
    added_addresses = 0

    for names, (low, high) in ((NEW_STREETS, STREET_MINUTES), (NEW_TOWNS, TOWN_MINUTES)):
        for address in names:
            if address in hub:
                continue
            minutes = rng.randint(low, high)
            hub[address] = minutes
            times[frozenset((WAREHOUSE, address))] = minutes
            added_addresses += 1

    addresses = sorted(hub)
    for index, source in enumerate(addresses):
        for target in addresses[index + 1 :]:
            key = frozenset((source, target))
            if key in times:
                continue
            limit = hub[source] + hub[target]
            times[key] = max(1, min(rng.randint(1, limit), limit))

    return times, added_addresses


def write_times(path: Path, times: dict[frozenset[str], int]) -> None:
    rows = [
        (source, target, minutes)
        for pair, minutes in times.items()
        for source, target in (sorted(pair, key=lambda point: (point != WAREHOUSE, point)),)
    ]
    rows.sort()
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle, lineterminator="\n")
        writer.writerow(["from", "to", "minutes"])
        writer.writerows(rows)


def report(times: dict[frozenset[str], int]) -> None:
    addresses = sorted({point for pair in times for point in pair if point != WAREHOUSE})
    expected = len(addresses) * (len(addresses) + 1) // 2
    hub = from_warehouse(times)
    violations = [
        (source, target)
        for index, source in enumerate(addresses)
        for target in addresses[index + 1 :]
        if times[frozenset((source, target))] > hub[source] + hub[target]
    ]

    print(f"Adresų: {len(addresses)}, porų: {len(times)} (laukiama {expected})")
    if len(times) != expected:
        raise SystemExit("Matrica nepilna – trūksta porų.")
    if violations:
        raise SystemExit(
            f"Kelio per sandėlį taisyklė pažeista {len(violations)} porų, "
            f"pvz. {violations[:3]}."
        )
    print("OK: matrica pilna ir tenkina kelio per sandėlį taisyklę.")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--check",
        action="store_true",
        help="Tik patikrinti esamą matricą (nepridėti adresų).",
    )
    args = parser.parse_args()

    times = read_times(OUTPUT)
    if not args.check:
        times, added = expand(times)
        write_times(OUTPUT, times)
        print(f"Pridėta adresų: {added}")

    report(times)


if __name__ == "__main__":
    main()
