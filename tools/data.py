
from __future__ import annotations

import argparse
import csv
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
CLIENTS = ("client_a", "client_b")
WAREHOUSE = "S"
SEED = 2026

MATRIX = DATA / "travel_times.csv"
ORDERS_LIBRARY = DATA / "orders_library.csv"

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

#: Kiek užsakymų tenka vienam adresui (miestas, gatvė).
TOWN_ORDERS = (2, 4)
STREET_ORDERS = (4, 6)

#: Matricos laikų žodynas: raktas – nesutvarkyta adresų pora (matrica simetriška).
Times = dict[frozenset[str], int]

#: Gatvės tipo žymenys, pagal kuriuos atskiriamas miestas nuo gatvės.
STREET_MARKERS = (" g. ", " pr. ", " pl. ", " kel. ")


def utf8_console() -> None:
    """Perjungia išvestį į UTF-8.

    Numatytoji Windows konsolė (``cp1252``) lietuviškų pranešimų nejstengia
    išspausdinti ir įrankis nulūžtų su ``UnicodeEncodeError``.
    """
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if reconfigure is not None:
            reconfigure(encoding="utf-8")


# ---------------------------------------------------------------------------
# Matrica (data/travel_times.csv)
# ---------------------------------------------------------------------------


def read_matrix(path: Path) -> Times:
    """Skaito ``from,to,minutes`` į nesutvarkytų porų žodyną."""
    times: Times = {}
    with path.open(encoding="utf-8", newline="") as handle:
        for row in csv.DictReader(handle):
            source = row["from"].strip()
            target = row["to"].strip()
            key = frozenset((source, target))
            if len(key) != 2:
                # Poros „S – S“ negali būti: kelionės laikas pačiam sau neturi prasmės.
                continue
            minutes = int(row["minutes"])
            previous = times.get(key)
            if previous is not None and previous != minutes:
                raise SystemExit(
                    f"{path.name}: pora {source}<->{target} duota du kartus "
                    f"skirtingai ({previous} ir {minutes})."
                )
            times[key] = minutes
    return times


def write_matrix(path: Path, times: Times) -> None:
    rows = []
    for pair, minutes in times.items():
        source, target = sorted(pair)
        if WAREHOUSE in pair:
            # Sandėlis failuose visada rašomas pirmas.
            source, target = WAREHOUSE, target if source == WAREHOUSE else source
        rows.append((source, target, minutes))
    rows.sort()
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle, lineterminator="\n")
        writer.writerow(["from", "to", "minutes"])
        writer.writerows(rows)


def matrix_addresses(times: Times) -> list[str]:
    """Visi matricos pristatymo adresai (be sandėlio)."""
    return sorted({point for pair in times for point in pair if point != WAREHOUSE})


def hub_minutes(times: Times) -> dict[str, int]:
    """Kelionės laikai nuo sandėlio kiekvienam adresui."""
    return {
        point: minutes
        for pair, minutes in times.items()
        if WAREHOUSE in pair
        for point in pair
        if point != WAREHOUSE
    }


def merge_clients(sources: list[Path]) -> int:
    """Sujungia klientų matricas į bendrą failą; grąžina užpildytų porų skaičių."""
    merged: Times = {}
    for path in sources:
        merged.update(read_matrix(path))

    addresses = matrix_addresses(merged)
    hub = hub_minutes(merged)
    without_hub = [address for address in addresses if address not in hub]
    if without_hub:
        raise SystemExit(f"Adresas {without_hub[0]!r} neturi kelionės laiko nuo S.")

    filled = 0
    for index, source in enumerate(addresses):
        for target in addresses[index + 1 :]:
            key = frozenset((source, target))
            if key not in merged:
                merged[key] = hub[source] + hub[target]
                filled += 1

    write_matrix(MATRIX, merged)
    print(f"Sujungta į {MATRIX.relative_to(ROOT)}, papildyta porų per sandėlį: {filled}")
    return filled


def expand(times: Times) -> int:
    """Prideda trūkstamus adresus ir poras; grąžina pridėtų adresų skaičių."""
    rng = random.Random(SEED)
    hub = hub_minutes(times)
    added = 0

    for names, (low, high) in ((NEW_STREETS, STREET_MINUTES), (NEW_TOWNS, TOWN_MINUTES)):
        for address in names:
            if address in hub:
                continue
            minutes = rng.randint(low, high)
            hub[address] = minutes
            times[frozenset((WAREHOUSE, address))] = minutes
            added += 1

    addresses = sorted(hub)
    for index, source in enumerate(addresses):
        for target in addresses[index + 1 :]:
            key = frozenset((source, target))
            if key in times:
                continue
            limit = hub[source] + hub[target]
            times[key] = max(1, min(rng.randint(1, limit), limit))

    return added


def check_matrix(times: Times) -> None:
    """Tikrina matricos pilnumą ir kelią per sandėlį.

    Kietai tikrinama:

    * ar kiekvienas adresas turi laiką nuo sandėlio ``S``;
    * ar kiekviena adresų pora turi laiką (matrica pilna);
    * ar galioja kelią per sandėlį apibūdinanti nelygybė
      ``t(A, B) <= t(A, S) + t(S, B)`` – būtent ji naudojama generuojant
      trūkstamas poras.

    Pilna trikampio nelygybė (``t(A, C) <= t(A, B) + t(B, C)``) pavyzdiniuose
    duomenyse negarantuojama: laikai sugeneruoti atsitiktinai laikantis tik
    kelio per sandėlį taisyklės, todėl pažeidimai tik suskaičiuojami ir
    parodomi, bet nelaikomi klaida. Maršruto algoritmui trikampio nelygybė
    nereikalinga.
    """
    addresses = matrix_addresses(times)
    nodes = [WAREHOUSE, *addresses]

    without_hub = [
        address for address in addresses if frozenset((WAREHOUSE, address)) not in times
    ]
    if without_hub:
        raise SystemExit(f"Matricoje nėra laiko nuo S: {without_hub}")

    missing = [
        (source, target)
        for index, source in enumerate(nodes)
        for target in nodes[index + 1 :]
        if frozenset((source, target)) not in times
    ]

    def minutes(source: str, target: str) -> int:
        return 0 if source == target else times[frozenset((source, target))]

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

    expected = len(addresses) * (len(addresses) + 1) // 2
    print(f"Adresų: {len(addresses)}, porų: {len(times)} (laukiama {expected})")
    if missing:
        raise SystemExit(
            f"Matrica nepilna – trūksta {len(missing)} porų, pvz. {missing[:3]}."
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


# ---------------------------------------------------------------------------
# Užsakymų biblioteka (data/orders_library.csv)
# ---------------------------------------------------------------------------


def is_town(address: str) -> bool:
    """Miestas neturi gatvės tipo žymens („g.“, „pr.“, „pl.“, „kel.“)."""
    return not any(marker in address for marker in STREET_MARKERS)


def build_library(addresses: list[str]) -> list[tuple[str, str]]:
    """Biblioteka: po 2–4 užsakymus miestui ir 4–6 gatvei, numeriai iš eilės."""
    rng = random.Random(SEED)
    per_address: list[tuple[str, str]] = []

    for address in addresses:
        low, high = TOWN_ORDERS if is_town(address) else STREET_ORDERS
        per_address.extend(
            (address, str(count)) for count in range(1, rng.randint(low, high) + 1)
        )

    return [
        (f"B-{number:04d}", address)
        for number, (address, _) in enumerate(sorted(per_address), start=1)
    ]


def write_library(rows: list[tuple[str, str]]) -> None:
    with ORDERS_LIBRARY.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle, lineterminator="\n")
        writer.writerow(["order_id", "address"])
        writer.writerows(rows)


def check_library(addresses: list[str]) -> None:
    if not ORDERS_LIBRARY.is_file():
        raise SystemExit(f"Nėra bibliotekos failo: {ORDERS_LIBRARY}")

    with ORDERS_LIBRARY.open(encoding="utf-8", newline="") as handle:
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


# ---------------------------------------------------------------------------
# Komandinė eilutė
# ---------------------------------------------------------------------------

COMMANDS = {
    "matrix": "sujungti klientų matricas į bendrą matricą ir patikrinti",
    "expand": "papildyti matricą naujais adresais (išplėsti iki 120 adresų)",
    "library": "perstatyti užsakymų biblioteką iš matricos adresų",
}


def run_matrix(check_only: bool) -> None:
    if not check_only:
        sources = [DATA / client / "travel_times.csv" for client in CLIENTS]
        existing = [path for path in sources if path.is_file()]
        if existing:
            merge_clients(existing)
        else:
            print(
                "Atskirų klientų matricų nebėra – naudojama esama bendra matrica "
                f"({MATRIX.relative_to(ROOT)})."
            )
    check_matrix(read_matrix(MATRIX))


def run_expand(check_only: bool) -> None:
    times = read_matrix(MATRIX)
    if not check_only:
        added = expand(times)
        write_matrix(MATRIX, times)
        print(f"Pridėta adresų: {added}")
    check_matrix(times)


def run_library(check_only: bool) -> None:
    addresses = matrix_addresses(read_matrix(MATRIX))
    if not check_only:
        rows = build_library(addresses)
        write_library(rows)
        print(f"Sugeneruota į {ORDERS_LIBRARY.relative_to(ROOT)}: {len(rows)} užsakymų")
    check_library(addresses)


HANDLERS = {
    "matrix": run_matrix,
    "expand": run_expand,
    "library": run_library,
}


def main() -> None:
    utf8_console()
    parser = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    subparsers = parser.add_subparsers(dest="command", required=True)
    for name, help_text in COMMANDS.items():
        command = subparsers.add_parser(name, help=help_text, description=help_text)
        command.add_argument(
            "--check",
            action="store_true",
            help="tik patikrinti esamus duomenis (nieko nerašyti)",
        )
    args = parser.parse_args()

    HANDLERS[args.command](args.check)


if __name__ == "__main__":
    main()
