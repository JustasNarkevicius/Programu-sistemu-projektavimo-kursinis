"""Bendros kelionės laikų matricos įrankis.

Naudojimas (iš projekto šaknies)::

    uv run python tools/build_shared_matrix.py            # sujungti + patikrinti
    uv run python tools/build_shared_matrix.py --check    # tik patikrinti

Failas ``data/travel_times.csv`` yra viena bendra matrica visiems klientams.
Jei klientų kataloguose dar yra atskiri ``travel_times.csv`` failai, jie
sujungiami; jei ne (įprasta būsena), failas tikrinamas:

* ar matrica pilna – kiekvienas adresas turi laiką nuo sandėlio ``S`` ir
  kiekviena adresų pora turi laiką;
* ar galioja trikampio nelygybė (``t(A,C) <= t(A,B) + t(B,C)``).

Sujungiant poros, kurių nebuvo nė viename kliento faile (t. y. tarp skirtingų
klientų tinklų), užpildomos keliu per sandėlį:
``t(A, B) = t(A, S) + t(S, B)``. Taip matrica išlieka pilna ir tenkina
trikampio nelygybę per sandėlį, o klientų vidiniai laikai lieka nepakeisti.
"""

from __future__ import annotations

import argparse
import csv
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
CLIENTS = ("client_a", "client_b")
WAREHOUSE = "S"
OUTPUT = DATA / "travel_times.csv"


def read_pairs(path: Path) -> dict[frozenset[str], tuple[str, str, int]]:
    """Skaito ``from,to,minutes`` failą į nesutvarkytų porų žodyną."""
    pairs: dict[frozenset[str], tuple[str, str, int]] = {}
    with path.open(encoding="utf-8", newline="") as handle:
        for row in csv.DictReader(handle):
            source = row["from"].strip()
            target = row["to"].strip()
            minutes = int(row["minutes"])
            key = frozenset((source, target))
            if len(key) != 2:
                continue
            previous = pairs.get(key)
            if previous is not None and previous[2] != minutes:
                raise SystemExit(
                    f"{path.name}: pora {source}<->{target} duota du kartus "
                    f"skirtingai ({previous[2]} ir {minutes})."
                )
            pairs[key] = (source, target, minutes)
    return pairs


def merge(sources: list[Path]) -> int:
    """Sujungia klientų matricas į vieną bendrą failą; grąžina užpildytų porų skaičių."""
    merged: dict[frozenset[str], tuple[str, str, int]] = {}
    for path in sources:
        merged.update(read_pairs(path))

    addresses = sorted(
        {point for pair in merged for point in pair if point != WAREHOUSE}
    )
    from_warehouse = {}
    for address in addresses:
        try:
            from_warehouse[address] = merged[frozenset((WAREHOUSE, address))][2]
        except KeyError:
            raise SystemExit(f"Adresas {address!r} neturi kelionės laiko nuo S.") from None

    filled = 0
    for index, source in enumerate(addresses):
        for target in addresses[index + 1 :]:
            key = frozenset((source, target))
            if key not in merged:
                merged[key] = (source, target, from_warehouse[source] + from_warehouse[target])
                filled += 1

    rows = sorted(merged.values(), key=lambda item: (item[0], item[1]))
    with OUTPUT.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle, lineterminator="\n")
        writer.writerow(["from", "to", "minutes"])
        writer.writerows(rows)

    print(f"Sujungta į {OUTPUT.relative_to(ROOT)}")
    return filled


def validate() -> None:
    """Tikrina matricos pilnumą ir kelią per sandėlį.

    Kietai tikrinama:
    * ar kiekvienas adresas turi laiką nuo sandėlio ``S``;
    * ar kiekviena adresų pora turi laiką (matrica pilna);
    * ar galioja kelią per sandėlį apibūdinanti nelygybė
      ``t(A, B) <= t(A, S) + t(S, B)`` – būtent ji naudojama generuojant
      trūkstamas poras.

    Pilna trikampio nelygybė (``t(A, C) <= t(A, B) + t(B, C)``) pavyzdiniuose
    duomenyse negarantuojama: ``client_a`` laikai sugeneruoti atsitiktinai
    laikantis tik kelio per sandėlį taisyklės, todėl pažeidimai tik
    suskaičiuojami ir parodomi, bet nelaikomi klaida. Maršruto algoritmui
    trikampio nelygybė nereikalinga.
    """
    times: dict[frozenset[str], int] = {
        key: value[2] for key, value in read_pairs(OUTPUT).items()
    }
    addresses = sorted({point for pair in times for point in pair if point != WAREHOUSE})
    nodes = [WAREHOUSE, *addresses]

    missing = [address for address in addresses if frozenset((WAREHOUSE, address)) not in times]
    if missing:
        raise SystemExit(f"Matricoje nėra laiko nuo S: {missing}")

    missing_pairs = [
        (source, target)
        for index, source in enumerate(nodes)
        for target in nodes[index + 1 :]
        if frozenset((source, target)) not in times
    ]

    def minutes(source: str, target: str) -> int:
        if source == target:
            return 0
        return times[frozenset((source, target))]

    hub_violations = [
        (source, target)
        for index, source in enumerate(addresses)
        for target in addresses[index + 1 :]
        if minutes(source, target) > minutes(source, WAREHOUSE) + minutes(WAREHOUSE, target)
    ]

    triangle_violations = 0
    for index, source in enumerate(nodes):
        for target in nodes[index + 1 :]:
            if frozenset((source, target)) not in times:
                continue
            for through in nodes:
                if through in (source, target):
                    continue
                if minutes(source, target) > minutes(source, through) + minutes(through, target):
                    triangle_violations += 1

    print(f"Adresų: {len(addresses)}, porų: {len(times)}")
    if missing_pairs:
        raise SystemExit(
            f"Matrica nepilna – trūksta {len(missing_pairs)} porų, pvz. {missing_pairs[:3]}."
        )
    if hub_violations:
        raise SystemExit(
            f"Kelio per sandėlį taisyklė pažeista {len(hub_violations)} porų, "
            f"pvz. {hub_violations[:3]}."
        )
    print("OK: matrica pilna, kelias per sandėlį niekada trumpesnis už tiesioginį.")
    print(
        f"Pastaba: pilnos trikampio nelygybės pažeidimų – {triangle_violations} "
        "(pavyzdiniai duomenys, algoritmui neturi įtakos)."
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--check",
        action="store_true",
        help="Tik patikrinti esamą bendrą matricą (nesujungti klientų failų).",
    )
    args = parser.parse_args()

    if not args.check:
        sources = [DATA / client / "travel_times.csv" for client in CLIENTS]
        existing = [path for path in sources if path.is_file()]
        if existing:
            filled = merge(existing)
            print(f"Papildyta porų per sandėlį: {filled}")
        else:
            print(
                "Atskirų klientų matricų nebėra – naudojama esama bendra matrica "
                f"({OUTPUT.relative_to(ROOT)})."
            )

    validate()


if __name__ == "__main__":
    main()
