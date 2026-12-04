"""Tank configuration and live state schemas."""

from pydantic import BaseModel, Field, model_validator

from app.schemas.common import TankStatus


class TankThresholds(BaseModel):
    """Alert percentage thresholds for a tank."""

    lowPct: float = Field(default=25.0, ge=0.0, le=100.0)
    criticalPct: float = Field(default=10.0, ge=0.0, le=100.0)
    fullPct: float = Field(default=95.0, ge=0.0, le=100.0)

    @model_validator(mode="after")
    def validate_ordering(self) -> "TankThresholds":
        """Ensure thresholds follow criticalPct < lowPct < fullPct."""
        if not (self.criticalPct < self.lowPct < self.fullPct):
            raise ValueError(
                "Thresholds must satisfy criticalPct < lowPct < fullPct."
            )
        return self


class TankCreate(BaseModel):
    """Payload to create a water tank configuration."""

    tankId: str = Field(
        ...,
        min_length=1,
        max_length=64,
        pattern=r"^[a-zA-Z0-9_-]+$",
        description="Unique tank identifier used as RTDB key.",
    )
    buildingId: str = Field(..., min_length=1, max_length=64)
    name: str = Field(..., min_length=1, max_length=120)
    heightCm: float = Field(..., gt=0.0, le=5000.0)
    capacityL: float = Field(..., gt=0.0, le=10_000_000.0)
    sensorOffsetCm: float = Field(default=0.0, ge=0.0, le=500.0)
    thresholds: TankThresholds = Field(default_factory=TankThresholds)


class TankUpdate(BaseModel):
    """Payload to partially update a tank's configuration."""

    buildingId: str | None = Field(default=None, min_length=1, max_length=64)
    name: str | None = Field(default=None, min_length=1, max_length=120)
    heightCm: float | None = Field(default=None, gt=0.0, le=5000.0)
    capacityL: float | None = Field(default=None, gt=0.0, le=10_000_000.0)
    sensorOffsetCm: float | None = Field(default=None, ge=0.0, le=500.0)
    thresholds: TankThresholds | None = None


class TankResponse(BaseModel):
    """Stored tank configuration returned by admin and query APIs."""

    tankId: str
    buildingId: str
    name: str
    heightCm: float
    capacityL: float
    sensorOffsetCm: float
    thresholds: TankThresholds


class TankLiveState(BaseModel):
    """Live telemetry state stored at live/{tankId}."""

    distanceCm: float = Field(..., ge=0.0)
    levelPct: float = Field(..., ge=0.0, le=100.0)
    liters: float = Field(..., ge=0.0)
    status: TankStatus
    batteryPct: float = Field(..., ge=0.0, le=100.0)
    rssiDbm: int = Field(..., ge=-150, le=0)
    lastSeen: int = Field(..., ge=0)
