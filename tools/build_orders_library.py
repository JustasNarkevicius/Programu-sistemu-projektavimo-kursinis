"""Didelės užsakymų bibliotekos (``data/orders_library.csv``) sudarymas.

Naudojimas (iš projekto šaknies)::

    uv run python tools/build_orders_library.py            # sukurti iš naujo
    uv run python tools/build_orders_library.py --check    # tik patikrinti

Biblioteka – tai **bendras neužpildytų užsakymų sąrašas**: kiekviena eilutė
yra vienas galimas užsakymas su ``order_id`` ir ``address``. Klientas
priskiriamas tik generavimo metu (žr.
:class:`kursinis.application.uzsakymu_generatorius.OrderGenerator`), todėl
ta pati biblioteka tinka ir ``client_a``, ir ``client_b``.

Biblioteka sudaroma tik iš adresų, kuriuos žino bendra kelionės laikų
matrica (``data/travel_times.csv``) – kitaip maršrutas negalėtų būti
apskaičiuotas. Gatvėms skiriama daugiau užsakymų nei miestams, nes taip
atrodytų realus sandėlio darbas, o vienam adresui tenkantys 2–6 užsakymai
leidžia patikrinti ir vienodų adresų taisyklę.
"""

from __future__ import annotations

import argparse
import csv
import random
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
MATRIX = DATA / "travel_times.csv"
OUTPUT = DATA / "orders_library.csv"
WAREHOUSE = "S"
SEED = 2026

#: Kiek užsakymų tenka vienam adresui (miestas, gatvė).
TOWN_ORDERS = (2, 4)
STREET_ORDERS = (4, 6)


def read_addresses(path: Path) -> list[str]:
    """Visi matricos pristatymo adresai (be sandėlio)."""
    with path.open(encoding="utf-8", newline="") as handle:
        return sorted(
            {
                point
                for row in csv.DictReader(handle)
                for point in (row["from"].strip(), row["to"].strip())
                if point != WAREHOUSE
            }
        )


def is_town(address: str) -> bool:
    """Miestas neturi gatvės tipo žymens („g.“, „pr.“, „pl.“, „kel.“)."""
    return not any(
        marker in address for marker in (" g. ", " pr. ", " pl. ", " kel. ")
    )


def build(addresses: list[str]) -> list[tuple[str, str]]:
    rng = random.Random(SEED)
    rows: list[tuple[str, str]] = []

    for address in addresses:
        low, high = TOWN_ORDERS if is_town(address) else STREET_ORDERS
        rows.extend((address, str(count)) for count in range(1, rng.randint(low, high) + 1))

    solution: list[tuple[str, str]] = []
    for number, (address, _) in enumerate(sorted(rows), start=1):
        solution.append((f"B-{number:04d}", address))
    return solution


def write(rows: list[tuple[str, str]]) -> None:
    with OUTPUT.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle, lineterminator="\n")
        writer.writerow(["order_id", "address"])
        writer.writerows(rows)


def check(addresses: list[str]) -> None:
    if not OUTPUT.is_file():
        raise SystemExit(f"Nėra bibliotekos failo: {OUTPUT}")

    with OUTPUT.open(encoding="utf-8", newline="") as handle:
        rows = [
            (row["order_id"].strip(), row["address"].strip())
            for row in csv.DictReader(handle)
        ]

    ids = [order_id for order_id, _ in rows]
    unknown = sorted({address for _, address in rows} - set(addresses))
    per_address: dict[str, int] = {}
    for _, address in rows:
        per_address[address] = per_address.get(address, 0) + 1

    print(f"Užsakymų: {len(rows)}; adresų: {len(per_address)}")
    print(
        f"Užsakymų vienam adresui: {min(per_address.values())}–"
        f"{max(per_address.values())}"
    )
    if len(ids) != len(set(ids)):
        raise SystemExit("Bibliotekoje pasikartoja order_id.")
    if unknown:
        raise SystemExit(f"Bibliotekoje yra matricoje nežinomų adresų: {unknown[:3]}")
    missing = sorted(set(addresses) - set(per_address))
    if missing:
        raise SystemExit(f"Dalis matricos adresų bibliotekoje nepanaudota: {missing[:3]}")
    print("OK: visi bibliotekos adresai yra matricoje, order_id unikalūs.")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--check",
        action="store_true",
        help="Tik patikrinti esamą biblioteką (neperskaityti iš naujo).",
    )
    args = parser.parse_args()

    addresses = read_addresses(MATRIX)
    if not args.check:
        rows = build(addresses)
        write(rows)
        print(f"Sugeneruota į {OUTPUT.relative_to(ROOT)}: {len(rows)} užsakymų")

    check(addresses)


if __name__ == "__main__":
    main()
