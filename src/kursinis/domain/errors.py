"""Domeno klaidos.

Kiekviena klaida turi aiškią reikšmę verslo požiūriu, kad sąsaja galėtų
parodyti prasmingą pranešimą, o testai – tikrinti konkretų atvejį.
"""


class RouteError(Exception):
    """Bazinė visų maršruto skaičiavimo klaidų klasė."""


class EmptyOrderListError(RouteError):
    """Nėra nė vieno užsakymo, kuriam galima generuoti maršrutą."""

    def __init__(self) -> None:
        super().__init__("Nepateiktas nė vienas užsakymas – maršrutas negeneruojamas.")


class MissingAddressError(RouteError):
    """Užsakymas neturi pristatymo adreso."""

    def __init__(self, order_id: str) -> None:
        self.order_id = order_id
        super().__init__(f"Užsakymas '{order_id}' neturi pristatymo adreso.")


class UnknownAddressError(RouteError):
    """Adreso nėra kelionės laikų matricoje."""

    def __init__(self, address: str) -> None:
        self.address = address
        super().__init__(
            f"Adresas '{address}' nerastas kelionės laikų matricoje – "
            "maršrutas negeneruojamas."
        )


class InvalidInitialRouteError(RouteError):
    """Pradinis maršrutas neatitinka pristatymo adresų aibės arba formos."""

    def __init__(self, reason: str) -> None:
        super().__init__(f"Neteisingas pradinis maršrutas: {reason}")


class CrossClientAccessError(RouteError):
    """Bandymas pasiekti kito kliento duomenis esamame kliento kontekste."""

    def __init__(self, requested_client_id: str, active_client_id: str) -> None:
        self.requested_client_id = requested_client_id
        self.active_client_id = active_client_id
        super().__init__(
            f"Prieiga uždrausta: klientas '{active_client_id}' negali pasiekti "
            f"kliento '{requested_client_id}' duomenų."
        )


class ClientDataError(RouteError):
    """Kliento duomenų failas nerastas arba neteisingos struktūros."""


class InvalidRouteError(RouteError):
    """Rankiniu būdu pateiktas (galutinis) maršrutas netinka užsakymams."""

    def __init__(self, reason: str) -> None:
        self.reason = reason
        super().__init__(f"Neteisingas maršrutas: {reason}")


class OrderGenerationError(RouteError):
    """Nepavyksta sugeneruoti atsitiktinių užsakymų iš bibliotekos."""

    def __init__(self, reason: str) -> None:
        self.reason = reason
        super().__init__(f"Užsakymų sugeneruoti nepavyko: {reason}")
