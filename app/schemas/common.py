"""Shared schema enums and common response models."""

from enum import StrEnum
from typing import Any

from pydantic import BaseModel


class TankStatus(StrEnum):
    """Computed operational status of a water tank."""

    FULL = "FULL"
    NORMAL = "NORMAL"
    LOW = "LOW"
    CRITICAL = "CRITICAL"


class GatewayStatus(StrEnum):
    """Operational status of a LoRa gateway."""

    ONLINE = "online"
    OFFLINE = "offline"


class UserRole(StrEnum):
    """Allowed user roles in Firebase RTDB users/{uid}."""

    ADMIN = "admin"
    RESIDENT = "resident"


class HealthResponse(BaseModel):
    """Health check response payload."""

    status: str
    service: str
    environment: str


class ErrorDetail(BaseModel):
    """Inner error structure for consistent JSON error responses."""

    code: str
    message: str
    details: dict[str, Any] | list[Any] | None = None


class ErrorResponse(BaseModel):
    """Envelope returned on all handled errors."""

    error: ErrorDetail
