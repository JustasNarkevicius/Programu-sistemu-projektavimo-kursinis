"""HTTP klientas Streamlit sąsajai.

Sąsaja neturi jokios verslo logikos: viską (užsakymus, maršrutus, nustatymus)
apskaičiuoja ir saugo API, o čia tik suformuojamos užklausos ir klaidos.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Any

import httpx

DEFAULT_API_URL = "http://127.0.0.1:8000"
DEFAULT_TIMEOUT_SECONDS = 20.0


class ApiError(Exception):

    def __init__(
        self,
        status_code: int | None,
        message: str,
        error: str | None = None,
    ) -> None:
        self.status_code = status_code
        self.error = error
        super().__init__(message)

    @property
    def is_auth_error(self) -> bool:
        return self.status_code == 401

    @property
    def is_permission_error(self) -> bool:
        return self.status_code == 403

    @property
    def is_bad_request(self) -> bool:
        return self.status_code is not None and 400 <= self.status_code < 500


@dataclass(frozen=True)
class Session:

    token: str
    email: str
    client_id: str
    role: str

    @property
    def can_write(self) -> bool:
        """Maršrutų generavimas ir koregavimas – abi rolės.

        Maršrutas yra kurjerio darbo įrankis, todėl jį generuoti ir koreguoti
        gali ir `courier`, ir `dispatcher` (`api/routers/routes.py`).
        """
        return self.role in {"dispatcher", "courier"}

    @property
    def can_configure(self) -> bool:
        """Kliento lygmens nustatymai ir užsakymų generavimas – tik dispečeris."""
        return self.role == "dispatcher"


class ApiClient:

    def __init__(
        self,
        base_url: str | None = None,
        token: str | None = None,
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        resolved = base_url or os.environ.get("KURSINIS_API_URL") or DEFAULT_API_URL
        self._base_url = resolved.rstrip("/")
        self._token = token
        self._transport = transport

    @property
    def base_url(self) -> str:
        return self._base_url

    def with_token(self, token: str) -> ApiClient:
        return ApiClient(self._base_url, token, self._transport)

    def health(self) -> dict[str, Any]:
        return self._request("GET", "/health")

    def login(self, email: str, password: str) -> Session:
        body = self._request(
            "POST",
            "/auth/login",
            json={"email": email, "password": password},
        )
        user = body["user"]
        return Session(
            token=body["access_token"],
            email=user["email"],
            client_id=user["client_id"],
            role=user["role"],
        )

    def me(self) -> dict[str, Any]:
        return self._request("GET", "/auth/me")

    def orders(self) -> list[dict[str, Any]]:
        return self._request("GET", "/orders")["orders"]

    def generate_orders(self, count: int | None = None) -> list[dict[str, Any]]:
        payload = {} if count is None else {"count": int(count)}
        return self._request("POST", "/orders/generate", json=payload)["orders"]

    def sample_orders(self) -> list[dict[str, Any]]:
        return self._request("POST", "/orders/sample")["orders"]

    def settings(self) -> dict[str, Any]:
        return self._request("GET", "/clients/me")

    def update_settings(
        self,
        *,
        unload_minutes: int | None = None,
        default_order_count: int | None = None,
    ) -> dict[str, Any]:
        payload: dict[str, Any] = {}
        if unload_minutes is not None:
            payload["unload_minutes"] = int(unload_minutes)
        if default_order_count is not None:
            payload["default_order_count"] = int(default_order_count)
        return self._request("PUT", "/clients/me", json=payload)

    def create_route(
        self,
        *,
        initial_sequence: list[str] | None = None,
        avoid_sequence: list[str] | None = None,
        seed: int | None = None,
    ) -> dict[str, Any]:
        payload: dict[str, Any] = {}
        if initial_sequence is not None:
            payload["initial_sequence"] = list(initial_sequence)
        if avoid_sequence is not None:
            payload["avoid_sequence"] = list(avoid_sequence)
        if seed is not None:
            payload["seed"] = int(seed)
        return self._request("POST", "/routes", json=payload)

    def evaluate_route(self, sequence: list[str]) -> dict[str, Any]:
        return self._request("POST", "/routes/evaluate", json={"sequence": list(sequence)})

    def edit_route(self, route_id: int, sequence: list[str]) -> dict[str, Any]:
        return self._request(
            "PATCH",
            f"/routes/{int(route_id)}",
            json={"sequence": list(sequence)},
        )

    def routes(self) -> list[dict[str, Any]]:
        return self._request("GET", "/routes")["routes"]

    def route(self, route_id: int) -> dict[str, Any]:
        return self._request("GET", f"/routes/{int(route_id)}")

    def _request(
        self,
        method: str,
        path: str,
        json: dict[str, Any] | None = None,
    ) -> Any:
        headers = {}
        if self._token:
            headers["Authorization"] = f"Bearer {self._token}"
        try:
            with self._http() as client:
                response = client.request(method, path, json=json, headers=headers)
        except httpx.HTTPError as error:
            raise ApiError(
                None,
                f"Nepavyksta prisijungti prie API {self._base_url} ({error}). "
                "Patikrinkite, ar serveris paleistas ir ar KURSINIS_API_URL teisingas.",
            ) from error

        if response.status_code >= 400:
            raise _to_api_error(response)
        if response.status_code == 204 or not response.content:
            return {}
        return response.json()


    def _http(self) -> httpx.Client:
        return httpx.Client(
            base_url=self._base_url,
            timeout=DEFAULT_TIMEOUT_SECONDS,
            transport=self._transport,
        )


def _to_api_error(response: httpx.Response) -> ApiError:
    error_name = None
    detail = f"HTTP {response.status_code}"
    try:
        body = response.json()
    except ValueError:
        body = None

    if isinstance(body, dict):
        error_name = body.get("error")
        raw = body.get("detail")
        if isinstance(raw, str):
            detail = raw
        elif isinstance(raw, list):
            detail = "; ".join(
                str(item.get("msg", item)) if isinstance(item, dict) else str(item)
                for item in raw
            )
    return ApiError(response.status_code, detail, error_name)


__all__ = ["ApiClient", "ApiError", "Session"]
