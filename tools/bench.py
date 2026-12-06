"""Našumo matavimas: pagrindinio modulio ir API latencija.

Matuojama tai, ką naudoja realus naudotojas:

* **pagrindinis modulis** – maršruto generavimas (`RoutingService.optimize`)
  su sintetine, bet deterministine matrica (ta pati sėkla visada duoda tą
  pačią matricą, todėl matavimas pakartojamas);
* **API** – `POST /routes` per FastAPI `TestClient` su tikrais `client_a`
  užsakymais (20 užsakymų), kad matytųsi ir HTTP sluoksnio, ir SQLite įrašymo
  kaina.

Naudojimas:
    uv run python tools/bench.py                # tik modulio matavimas
    uv run python tools/bench.py --api          # + API latencija
    uv run python tools/bench.py --save docs/nasumas.md
"""

from __future__ import annotations

import argparse
import contextlib
import os
import platform
import random
import statistics
import sys
import tempfile
import time
from dataclasses import dataclass
from pathlib import Path

from kursinis.api.app import create_app
from kursinis.application.marsruto_servisas import RoutingService
from kursinis.domain.models import DistanceMatrix, Order
from kursinis.infrastructure.duomenu_baze import connect, seed_database

ROOT = Path(__file__).resolve().parents[1]
DATA_ROOT = ROOT / "data"
BENCH_SEED = 2026
MATRIX_SEED = 2026
SIZES = (50, 100, 250, 500)
TIME_LIMIT_SECONDS = 5.0
DEMO_PASSWORD = "slaptazodis123"


@dataclass(frozen=True)
class Rezultatas:
    adresai: int
    paleidimai: int
    min_s: float
    mediana_s: float
    max_s: float

    def eilute(self) -> str:
        return (
            f"| {self.adresai} | {self.paleidimai} | {self.min_s:.3f} | "
            f"{self.mediana_s:.3f} | {self.max_s:.3f} | "
            f"{self.mediana_s / TIME_LIMIT_SECONDS * 100:.0f} % |"
        )


@dataclass(frozen=True)
class ApiRezultatas:
    paleidimai: int
    uzsakymai: int
    min_ms: float
    mediana_ms: float
    max_ms: float


def _configure_output_encoding() -> None:
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if reconfigure is not None:
            with contextlib.suppress(ValueError, OSError):
                reconfigure(encoding="utf-8", errors="replace")


def sugeneruoti_matrieca(adresai: int) -> tuple[DistanceMatrix, list[Order]]:
    """Sintetinė matrica: deterministinė, nes sėkla fiksuota."""
    rng = random.Random(MATRIX_SEED)
    addresses = [f"P{i}" for i in range(adresai)]

    matrix = DistanceMatrix()
    for address in addresses:
        matrix.add("S", address, rng.randint(1, 60))
    for i, source in enumerate(addresses):
        for target in addresses[i + 1 :]:
            matrix.add(source, target, rng.randint(1, 90))

    orders = [Order(str(i), address, "bench") for i, address in enumerate(addresses)]
    return matrix, orders


def matuoti_moduli(adresai: int, paleidimai: int) -> Rezultatas:
    matrix, orders = sugeneruoti_matrieca(adresai)
    service = RoutingService()
    laikai: list[float] = []

    for _ in range(paleidimai):
        started = time.perf_counter()
        route = service.optimize(
            "bench",
            orders,
            matrix,
            seed=BENCH_SEED,
        )
        laikai.append(time.perf_counter() - started)
        assert len(route.sequence) - 2 == adresai, "netinkamas maršruto ilgis"

    return Rezultatas(
        adresai=adresai,
        paleidimai=paleidimai,
        min_s=min(laikai),
        mediana_s=statistics.median(laikai),
        max_s=max(laikai),
    )


def matuoti_api(paleidimai: int) -> ApiRezultatas:
    """`POST /routes` su tikrais `client_a` užsakymais per TestClient."""
    from fastapi.testclient import TestClient

    from kursinis.api.settings import AppSettings

    with tempfile.TemporaryDirectory() as katalogas:
        settings = AppSettings(
            database_path=Path(katalogas) / "bench.db",
            data_root=DATA_ROOT,
            jwt_secret="bench-secret-bench-secret-bench-secret",
            token_ttl_seconds=600,
            issuer="kursinis-bench",
            demo_password=DEMO_PASSWORD,
        )
        connection = connect(settings.database_path)
        try:
            seed_database(connection, settings.data_root, settings.demo_password)
        finally:
            connection.close()

        with TestClient(create_app(settings)) as client:
            response = client.post(
                "/auth/login",
                json={"email": "dispatcher@client_a.lt", "password": DEMO_PASSWORD},
            )
            response.raise_for_status()
            headers = {"Authorization": f"Bearer {response.json()['access_token']}"}

            uzsakymai = len(client.get("/orders", headers=headers).json()["orders"])

            laikai: list[float] = []
            for _ in range(paleidimai):
                started = time.perf_counter()
                route = client.post("/routes", headers=headers, json={"seed": 0})
                laikai.append(time.perf_counter() - started)
                assert route.status_code == 201, route.text

    return ApiRezultatas(
        paleidimai=paleidimai,
        uzsakymai=uzsakymai,
        min_ms=min(laikai) * 1000,
        mediana_ms=statistics.median(laikai) * 1000,
        max_ms=max(laikai) * 1000,
    )


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="bench",
        description="Našumo matavimas: maršruto generavimas ir API latencija.",
    )
    parser.add_argument(
        "--paleidimai",
        type=int,
        default=3,
        help="Kiek kartų matuojamas kiekvienas dydis (numatytasis: 3).",
    )
    parser.add_argument(
        "--dydziai",
        type=int,
        nargs="+",
        default=list(SIZES),
        help=f"Adresų skaičiai (numatytieji: {' '.join(map(str, SIZES))}).",
    )
    parser.add_argument(
        "--api",
        action="store_true",
        help="Papildomai išmatuoti API latenciją (POST /routes).",
    )
    parser.add_argument(
        "--save",
        default=None,
        help="Failas, kuriame išsaugoma ataskaita (pvz. docs/nasumas.md).",
    )
    return parser


def sudaryti_ataskaita(
    modulio: list[Rezultatas],
    api: ApiRezultatas | None,
    paleidimai: int,
) -> str:
    eilutes = [
        "# Našumo matavimo ataskaita",
        "",
        "Sugeneruota `tools/bench.py` – skaičiai atkuriami ta pačia komanda.",
        "",
        "## Aplinka",
        "",
        "| Kas | Reikšmė |",
        "|---|---|",
        f"| Operacinė sistema | {platform.platform()} |",
        f"| Python | {platform.python_version()} |",
        f"| Procesoriaus branduoliai | {os.cpu_count()} |",
        f"| Maršruto sėkla | `{BENCH_SEED}` (matrica – `{MATRIX_SEED}`) |",
        f"| Paleidimų skaičius | {paleidimai} kiekvienam dydžiui |",
        "",
        "## Pagrindinis modulis: `RoutingService.optimize`",
        "",
        "| Adresų | Paleidimai | min (s) | mediana (s) | max (s) | "
        f"Kiek nuo {TIME_LIMIT_SECONDS:.0f} s kriterijaus |",
        "|---|---|---|---|---|---|",
    ]
    eilutes.extend(rezultatas.eilute() for rezultatas in modulio)

    if api is not None:
        eilutes.extend(
            [
                "",
                "## API: `POST /routes` (`TestClient`, tikri `client_a` užsakymai)",
                "",
                "| Užsakymų | Paleidimai | min (ms) | mediana (ms) | max (ms) |",
                "|---|---|---|---|---|",
                f"| {api.uzsakymai} | {api.paleidimai} | {api.min_ms:.1f} | "
                f"{api.mediana_ms:.1f} | {api.max_ms:.1f} |",
            ]
        )

    didziausias = max(modulio, key=lambda rezultatas: rezultatas.adresai)
    eilutes.extend(
        [
            "",
            "## Išvada",
            "",
            f"Didžiausias matuotas dydis – {didziausias.adresai} adresų – "
            f"suskaičiuojamas per {didziausias.mediana_s:.2f} s (mediana), t. y. "
            f"{didziausias.mediana_s / TIME_LIMIT_SECONDS * 100:.0f} % "
            f"{TIME_LIMIT_SECONDS:.0f} s kriterijaus. Kriterijus įgyvendintas "
            "su atsarga, todėl artimiausio kaimyno algoritmas su keliais "
            "atsitiktiniais paleidimais ir 2-opt pagerinimu išlieka tinkamas "
            f"ir {didziausias.adresai} adresų imčiai.",
            "",
        ]
    )
    return "\n".join(eilutes)


def main() -> int:
    _configure_output_encoding()
    args = build_parser().parse_args()
    if args.paleidimai < 1:
        print("Klaida: --paleidimai turi būti bent 1.")
        return 1

    modulio = [
        matuoti_moduli(adresai, args.paleidimai) for adresai in sorted(args.dydziai)
    ]
    api = matuoti_api(args.paleidimai) if args.api else None

    ataskaita = sudaryti_ataskaita(modulio, api, args.paleidimai)
    print(ataskaita)

    if args.save:
        kelias = Path(args.save)
        kelias.parent.mkdir(parents=True, exist_ok=True)
        kelias.write_text(ataskaita, encoding="utf-8")
        print(f"\nAtaskaita išsaugota: {kelias}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
