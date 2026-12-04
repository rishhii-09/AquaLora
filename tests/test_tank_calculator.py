"""Unit tests for tank depth, percentage, liters, and status calculations."""

import pytest

from app.core.exceptions import DomainValidationError
from app.schemas.common import TankStatus
from app.schemas.tank import TankResponse, TankThresholds
from app.services.tank_calculator import clamp, classify_tank_status, compute_tank_metrics


def test_clamp_bounds() -> None:
    assert clamp(-5.0, 0.0, 200.0) == 0.0
    assert clamp(250.0, 0.0, 200.0) == 200.0
    assert clamp(120.5, 0.0, 200.0) == 120.5


@pytest.mark.parametrize(
    ("distance_cm", "expected_depth", "expected_pct", "expected_liters", "expected_status"),
    [
        # height=200, offset=20, capacity=10000 => full water surface at distance=20
        (20.0, 200.0, 100.0, 10000.0, TankStatus.FULL),
        # Over-full distance < sensorOffsetCm clamps to 100%
        (5.0, 200.0, 100.0, 10000.0, TankStatus.FULL),
        # Exact FULL threshold boundary (95%) => waterDepth=190 => distance=30
        (30.0, 190.0, 95.0, 9500.0, TankStatus.FULL),
        # Normal mid-level (50%) => waterDepth=100 => distance=120
        (120.0, 100.0, 50.0, 5000.0, TankStatus.NORMAL),
        # Exact LOW threshold boundary (25%) => waterDepth=50 => distance=170
        (170.0, 50.0, 25.0, 2500.0, TankStatus.LOW),
        # Between CRITICAL and LOW (15%) => waterDepth=30 => distance=190
        (190.0, 30.0, 15.0, 1500.0, TankStatus.LOW),
        # Exact CRITICAL threshold boundary (10%) => waterDepth=20 => distance=200
        (200.0, 20.0, 10.0, 1000.0, TankStatus.CRITICAL),
        # Empty tank => distance=220 => waterDepth=0
        (220.0, 0.0, 0.0, 0.0, TankStatus.CRITICAL),
        # Distance beyond tank bottom clamps to 0%
        (300.0, 0.0, 0.0, 0.0, TankStatus.CRITICAL),
    ],
)
def test_compute_tank_metrics_formula_and_statuses(
    sample_tank: TankResponse,
    distance_cm: float,
    expected_depth: float,
    expected_pct: float,
    expected_liters: float,
    expected_status: TankStatus,
) -> None:
    metrics = compute_tank_metrics(distance_cm, sample_tank)
    assert metrics.water_depth_cm == expected_depth
    assert metrics.level_pct == expected_pct
    assert metrics.liters == expected_liters
    assert metrics.status == expected_status


def test_custom_thresholds() -> None:
    thresholds = TankThresholds(criticalPct=15.0, lowPct=30.0, fullPct=90.0)
    assert classify_tank_status(90.0, thresholds) == TankStatus.FULL
    assert classify_tank_status(89.9, thresholds) == TankStatus.NORMAL
    assert classify_tank_status(30.0, thresholds) == TankStatus.LOW
    assert classify_tank_status(15.0, thresholds) == TankStatus.CRITICAL


def test_negative_distance_raises_validation_error(sample_tank: TankResponse) -> None:
    with pytest.raises(DomainValidationError, match="negative"):
        compute_tank_metrics(-1.0, sample_tank)


def test_invalid_tank_height_raises_validation_error(sample_tank: TankResponse) -> None:
    bad_tank = sample_tank.model_copy(update={"heightCm": 0.0})
    with pytest.raises(DomainValidationError, match="heightCm"):
        compute_tank_metrics(50.0, bad_tank)
