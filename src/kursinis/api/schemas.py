"""Užklausų ir atsakymų schemos (pydantic)."""

from __future__ import annotations

from pydantic import BaseModel, Field


class LoginRequest(BaseModel):

    email: str = Field(min_length=3, examples=["dispatcher@client_a.lt"])
    password: str = Field(min_length=1, examples=["slaptazodis123"])


class UserResponse(BaseModel):

    email: str
    client_id: str
    role: str


class TokenResponse(BaseModel):

    access_token: str
    token_type: str = "bearer"
    expires_in: int
    user: UserResponse


class OrderResponse(BaseModel):

    order_id: str
    address: str
    client_id: str


class OrdersResponse(BaseModel):

    client_id: str
    orders: list[OrderResponse]


class GenerateOrdersRequest(BaseModel):

    count: int | None = Field(default=None, ge=1, le=500)
    seed: int | None = None


class ClientSettingsResponse(BaseModel):

    client_id: str
    unload_minutes: int
    default_order_count: int


class ClientSettingsUpdate(BaseModel):

    unload_minutes: int | None = Field(default=None, ge=0, le=120)
    default_order_count: int | None = Field(default=None, ge=1, le=500)


class RouteStepResponse(BaseModel):

    index: int
    address: str
    travel_minutes: int
    unload_minutes: int
    total_minutes: int


class RouteSummaryResponse(BaseModel):

    route_id: int
    client_id: str
    sequence: list[str]
    total_minutes: int
    improved: bool
    seed: int | None
    created_by: str
    created_at: str


class RouteResponse(RouteSummaryResponse):

    steps: list[RouteStepResponse]


class RouteListResponse(BaseModel):

    client_id: str
    routes: list[RouteSummaryResponse]


class RouteGenerateRequest(BaseModel):

    initial_sequence: list[str] | None = Field(
        default=None,
        description="Pradinė seka; nenurodžius imama atsitiktinė.",
    )
    avoid_sequence: list[str] | None = Field(
        default=None,
        description="Seka, kurios kartoti nenorima (sąsajos „Generuoti iš naujo“).",
    )
    seed: int | None = Field(default=None, description="Sėkla rezultatui atkartoti.")


class RouteEvaluateRequest(BaseModel):

    sequence: list[str] = Field(min_length=1, examples=[["A", "B", "C"]])


class RouteEvaluationResponse(BaseModel):

    sequence: list[str]
    total_minutes: int
    steps: list[RouteStepResponse]


class RouteEditRequest(BaseModel):

    sequence: list[str] = Field(min_length=1, examples=[["A", "B", "C"]])


class HealthResponse(BaseModel):

    status: str
    database: str
    clients: int
    users: int


__all__ = [
    "ClientSettingsResponse",
    "ClientSettingsUpdate",
    "GenerateOrdersRequest",
    "HealthResponse",
    "LoginRequest",
    "OrderResponse",
    "OrdersResponse",
    "RouteEditRequest",
    "RouteEvaluateRequest",
    "RouteEvaluationResponse",
    "RouteGenerateRequest",
    "RouteListResponse",
    "RouteResponse",
    "RouteStepResponse",
    "RouteSummaryResponse",
    "TokenResponse",
    "UserResponse",
]
