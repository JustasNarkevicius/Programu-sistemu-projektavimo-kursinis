"""Atsitiktinių užsakymų generavimas iš didelės bibliotekos.

Užduotis, kurią sprendžia šis sluoksnis: **kiekvienas generavimas turi duoti
naujus užsakymus**, bet jie visada turi būti to kliento ir iš matricos
žinomų adresų. Todėl:

* imtis imama atsitiktinai iš bendros bibliotekos (be pakartojimų),
* kiekvienam užsakymui priskiriamas prašytas ``client_id``,
* perdavus ``seed`` imtis atkuriama (demonstracijai ir testams).

Sąsaja šio modulio neperrašo – ji tik kviečia :meth:`OrderGenerator.generate`
tiek kartų, kiek reikia.
"""

from __future__ import annotations

import random
from collections.abc import Collection
from dataclasses import dataclass

from ..domain.errors import OrderGenerationError
from ..domain.models import Order
from ..infrastructure.uzsakymu_biblioteka import OrderLibrary

#: Kiek užsakymų generuojama, kai skaičius nenurodytas.
DEFAULT_COUNT = 12

#: Kiek kartų bandoma, kol gaunama imtis, besiskirianti nuo ankstesnės.
NEW_ATTEMPTS = 5


@dataclass(frozen=True)
class GeneratedOrders:
    """Vieno generavimo rezultatas – užsakymai ir juos nulėmusi sėkla."""

    client_id: str
    orders: list[Order]
    seed: int | None
    library_size: int

    def __len__(self) -> int:
        return len(self.orders)


class OrderGenerator:
    """Generuoja atsitiktinius kliento užsakymus iš bendros bibliotekos."""

    def __init__(self, library: OrderLibrary) -> None:
        self._library = library

    @property
    def library_size(self) -> int:
        return self._library.size

    def generate(
        self,
        client_id: str,
        count: int | None = None,
        seed: int | None = None,
    ) -> GeneratedOrders:
        """Sugeneruoja ``count`` naujų užsakymų, priskirtų ``client_id``."""
        self._assert_client(client_id)

        requested = DEFAULT_COUNT if count is None else int(count)
        picked = self._library.sample(requested, random.Random(seed))

        orders = [
            Order(order_id=entry.order_id, address=entry.address, client_id=client_id)
            for entry in picked
        ]
        return GeneratedOrders(
            client_id=client_id,
            orders=orders,
            seed=seed,
            library_size=self._library.size,
        )

    def generate_new(
        self,
        client_id: str,
        count: int | None = None,
        previous_ids: Collection[str] = (),
        seed: int | None = None,
    ) -> GeneratedOrders:
        """Generuoja taip, kad imtis **nesutaptų** su ankstesne.

        Taisyklė „kiekvienas generavimas duoda naujus užsakymus“ priklauso
        šiam sluoksniui, o ne sąsajai: sąsaja tik perduoda ankstesnių
        užsakymų numerius. Jei per :data:`NEW_ATTEMPTS` bandymus naujos
        imties gauti nepavyksta (labai maža biblioteka), grąžinama
        paskutinė – be klaidos, kad sąsaja nelūžtų.
        """
        self._assert_client(client_id)
        previous = set(previous_ids)
        requested = DEFAULT_COUNT if count is None else int(count)

        chooser = random.Random(seed)
        attempt: GeneratedOrders | None = None
        for _ in range(NEW_ATTEMPTS):
            attempt = self.generate(
                client_id, requested, seed=chooser.randrange(1, 1_000_000)
            )
            if {order.order_id for order in attempt.orders} != previous:
                return attempt

        assert attempt is not None  # NEW_ATTEMPTS >= 1
        return attempt

    def _assert_client(self, client_id: str) -> None:
        if not client_id or not client_id.strip():
            raise OrderGenerationError("nenurodytas klientas.")
