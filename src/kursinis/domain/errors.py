class RouteError(Exception):
    pass


class EmptyOrderListError(RouteError):

    def __init__(self) -> None:
        super().__init__("Nepateiktas nė vienas užsakymas – maršrutas negeneruojamas.")


class MissingAddressError(RouteError):

    def __init__(self, order_id: str) -> None:
        self.order_id = order_id
        super().__init__(f"Užsakymas '{order_id}' neturi pristatymo adreso.")


class UnknownAddressError(RouteError):

    def __init__(self, address: str) -> None:
        self.address = address
        super().__init__(
            f"Adresas '{address}' nerastas kelionės laikų matricoje – "
            "maršrutas negeneruojamas."
        )


class InvalidInitialRouteError(RouteError):

    def __init__(self, reason: str) -> None:
        super().__init__(f"Neteisingas pradinis maršrutas: {reason}")


class CrossClientAccessError(RouteError):

    def __init__(self, requested_client_id: str, active_client_id: str) -> None:
        self.requested_client_id = requested_client_id
        self.active_client_id = active_client_id
        super().__init__(
            f"Prieiga uždrausta: klientas '{active_client_id}' negali pasiekti "
            f"kliento '{requested_client_id}' duomenų."
        )


class ClientDataError(RouteError):
    pass


class InvalidRouteError(RouteError):

    def __init__(self, reason: str) -> None:
        self.reason = reason
        super().__init__(f"Neteisingas maršrutas: {reason}")


class RouteNotFoundError(RouteError):

    def __init__(self, route_id: int | str) -> None:
        self.route_id = route_id
        super().__init__(f"Maršrutas '{route_id}' nerastas.")


class AuthenticationError(RouteError):

    def __init__(self, reason: str = "neprisijungta arba baigėsi sesijos galiojimas") -> None:
        self.reason = reason
        super().__init__(f"Prisijungimas nepavyko: {reason}.")


class PermissionDeniedError(RouteError):

    def __init__(self, role: str, action: str) -> None:
        self.role = role
        self.action = action
        super().__init__(
            f"Rolė '{role}' negali atlikti veiksmo '{action}'."
        )


class OrderGenerationError(RouteError):

    def __init__(self, reason: str) -> None:
        self.reason = reason
        super().__init__(f"Užsakymų sugeneruoti nepavyko: {reason}")
