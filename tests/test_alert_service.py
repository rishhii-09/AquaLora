"""Unit tests for alert generation, deduplication, and acknowledgement."""

import pytest

from app.core.exceptions import NotFoundError
from app.schemas.alert import AlertType
from app.schemas.common import TankStatus
from app.schemas.tank import TankResponse
from app.services.alert_service import AlertService
from tests.conftest import InMemoryAlertRepository


@pytest.mark.asyncio
async def test_alert_deduplication_and_recreation_after_ack(
    alert_repo: InMemoryAlertRepository,
    sample_tank: TankResponse,
) -> None:
    service = AlertService(alert_repo)

    first = await service.evaluate_telemetry_alerts(
        tank=sample_tank,
        status=TankStatus.CRITICAL,
        level_pct=5.0,
        battery_pct=80.0,
        ts=1000,
    )
    assert len(first) == 1
    assert first[0].type == AlertType.TANK_CRITICAL

    # Repeated CRITICAL reading while still unacknowledged should not duplicate
    second = await service.evaluate_telemetry_alerts(
        tank=sample_tank,
        status=TankStatus.CRITICAL,
        level_pct=4.0,
        battery_pct=80.0,
        ts=2000,
    )
    assert second == []

    # Acknowledge the existing alert, then another CRITICAL reading creates a new one
    acked = await service.acknowledge_alert(first[0].alertId, acknowledged=True)
    assert acked.acknowledged is True

    third = await service.evaluate_telemetry_alerts(
        tank=sample_tank,
        status=TankStatus.CRITICAL,
        level_pct=3.0,
        battery_pct=10.0,  # also triggers LOW_BATTERY
        ts=3000,
    )
    assert {a.type for a in third} == {AlertType.TANK_CRITICAL, AlertType.LOW_BATTERY}


@pytest.mark.asyncio
async def test_acknowledge_missing_alert_raises_not_found(
    alert_repo: InMemoryAlertRepository,
) -> None:
    service = AlertService(alert_repo)
    with pytest.raises(NotFoundError):
        await service.acknowledge_alert("does-not-exist")
