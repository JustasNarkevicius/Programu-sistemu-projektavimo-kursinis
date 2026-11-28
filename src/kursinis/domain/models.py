"""Domeno modeliai.

Čia nėra jokio I/O – tik duomenų struktūros ir su jomis susijusios
nekintamos (immutable) taisyklės.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from .errors import UnknownAddressError

#: Sandėlio raktas kelionės laikų matricoje.
WAREHOUSE_KEY = "S"


@dataclass(frozen=True)
class Order:
    """Vienas pristatymo užsakymas, priklausantis konkrečiam klientui."""

    order_id: str
    address: str
    client_id: str


@dataclass(frozen=True)
class LibraryOrder:
    """Užsakymas iš bendros bibliotekos – dar nepriskirtas klientui.

    Biblioteka laiko tik tai, ką turi pats užsakymas (numerį ir adresą).
    Klientas priskiriamas generavimo metu, todėl ta pati biblioteka tinka
    visiems klientams ir nesuteikia prieigos prie svetimų užsakymų.
    """

    order_id: str
    address: str


@dataclass(frozen=True)
class Route:
    """Sugeneruotas maršrutas.

    ``sequence`` visada prasideda ir baigiasi sandėliu.
    ``improved`` nurodo, ar rezultatas geresnis už pradinį maršrutą.
    """

    sequence: tuple[str, ...]
    total_minutes: int
    improved: bool

    def __str__(self) -> str:
        return " -> ".join(self.sequence)


@dataclass(frozen=True)
class DistanceMatrix:
    """Kelionės laikų matrica minutėmis.

    Matrica laikoma simetriška: jei CSV pateikia tik vieną kryptį,
    atvirkštinė kryptis užpildoma automatiškai.
    """

    _times: dict[tuple[str, str], int] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if self._times and WAREHOUSE_KEY not in self.known_addresses():
            raise ValueError(
                f"Matricoje turi būti sandėlio raktas '{WAREHOUSE_KEY}'."
            )

    def add(self, source: str, target: str, minutes: int) -> None:
        """Užregistruoja kelionės laiką abiem kryptimis."""
        if minutes < 0:
            raise ValueError(
                f"Kelionės laikas negali būti neigiamas ({source} -> {target})."
            )
        self._times[(source, target)] = minutes
        self._times[(target, source)] = minutes

    def minutes(self, source: str, target: str) -> int:
        """Grąžina kelionės laiką; nežinomas adresas – klaida.

        To paties taško kelionė visada kainuoja 0 minučių.
        """
        if source == target:
            if not self.has(source):
                raise UnknownAddressError(source)
            return 0
        try:
            return self._times[(source, target)]
        except KeyError:
            # Klaidoje įvardijamas tas taškas, kurio matricoje tikrai nėra:
            # jei šaltinis žinomas, kaltas yra tikslas (ir atvirkščiai).
            unknown = target if self.has(source) else source
            raise UnknownAddressError(unknown) from None

    def known_addresses(self) -> set[str]:
        """Visi matricoje žinomi taškai (įskaitant sandėlį)."""
        return {point for pair in self._times for point in pair} or {WAREHOUSE_KEY}

    def has(self, address: str) -> bool:
        return any(address in pair for pair in self._times)

    def delivery_addresses(self) -> set[str]:
        """Pristatymo taškai be sandėlio."""
        return self.known_addresses() - {WAREHOUSE_KEY}
