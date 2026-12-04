"""Pure tank volume, percentage, and status calculation logic."""

from dataclasses import dataclass

from app.core.exceptions import DomainValidationError
from app.schemas.common import TankStatus
from app.schemas.tank import TankResponse, TankThresholds


@dataclass(frozen=True)
class TankMetrics:
    """Calculated water depth, fill percentage, volume, and operational status."""

    water_depth_cm: float
    level_pct: float
    liters: float
    status: TankStatus


def clamp(value: float, minimum: float, maximum: float) -> float:
    """Clamp a numeric value inclusively between minimum and maximum."""
    return max(minimum, min(value, maximum))


def classify_tank_status(level_pct: float, thresholds: TankThresholds) -> TankStatus:
    """Determine tank operational status from fill percentage and configured thresholds."""
    if level_pct >= thresholds.fullPct:
        return TankStatus.FULL
    if level_pct <= thresholds.criticalPct:
        return TankStatus.CRITICAL
    if level_pct <= thresholds.lowPct:
        return TankStatus.LOW
    return TankStatus.NORMAL


def compute_tank_metrics(distance_cm: float, tank: TankResponse) -> TankMetrics:
    """Compute water depth, fill percentage, liters, and status for an ultrasonic reading."""
    if tank.heightCm <= 0:
        raise DomainValidationError(
            f"Tank '{tank.tankId}' has invalid heightCm={tank.heightCm}; must be > 0."
        )
    if distance_cm < 0:
        raise DomainValidationError(
            f"Invalid distanceCm={distance_cm}; distance cannot be negative."
        )

    water_depth = clamp(
        tank.heightCm + tank.sensorOffsetCm - distance_cm,
        0.0,
        tank.heightCm,
    )
    raw_level_pct = (water_depth / tank.heightCm) * 100.0
    raw_liters = (raw_level_pct / 100.0) * tank.capacityL
    status = classify_tank_status(raw_level_pct, tank.thresholds)

    return TankMetrics(
        water_depth_cm=round(water_depth, 2),
        level_pct=round(raw_level_pct, 2),
        liters=round(raw_liters, 2),
        status=status,
    )
