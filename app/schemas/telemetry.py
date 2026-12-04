"""Gateway, telemetry ingestion, and history schemas."""

from pydantic import BaseModel, Field

from app.schemas.common import GatewayStatus, TankStatus
from app.schemas.tank import TankLiveState


class TelemetryIngestRequest(BaseModel):
    """Payload sent by a LoRa gateway (or simulator) to ingest a tank reading."""

    gatewayId: str = Field(
        ...,
        min_length=1,
        max_length=64,
        pattern=r"^[a-zA-Z0-9_-]+$",
    )
    tankId: str = Field(
        ...,
        min_length=1,
        max_length=64,
        pattern=r"^[a-zA-Z0-9_-]+$",
    )
    distanceCm: float = Field(..., ge=0.0, le=5000.0)
    batteryPct: float = Field(..., ge=0.0, le=100.0)
    rssiDbm: int = Field(..., ge=-150, le=0)
    ts: int | None = Field(
        default=None,
        ge=0,
        description="Optional reading timestamp in Unix epoch milliseconds.",
    )


class TelemetryIngestResponse(BaseModel):
    """Result returned after computing tank metrics and persisting telemetry."""

    tankId: str
    gatewayId: str
    live: TankLiveState
    status: TankStatus
    alertCreated: str | None = None


class HistoryPoint(BaseModel):
    """Single historical datapoint stored at history/{tankId}/raw/{timestamp}."""

    ts: int
    levelPct: float
    liters: float


class GatewayHeartbeatRequest(BaseModel):
    """Heartbeat payload sent by a gateway."""

    status: GatewayStatus = GatewayStatus.ONLINE
    ts: int | None = Field(default=None, ge=0)


class GatewayResponse(BaseModel):
    """Gateway status record stored at gateways/{gwId}."""

    gatewayId: str
    lastSeen: int
    status: GatewayStatus
