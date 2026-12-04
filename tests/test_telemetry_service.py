"""Unit tests for telemetry ingestion service."""

import pytest

from app.core.exceptions import NotFoundError
from app.schemas.common import GatewayStatus, TankStatus
from app.schemas.tank import TankResponse
from app.schemas.telemetry import TelemetryIngestRequest
from app.services.alert_service import AlertService
from app.services.telemetry_service import TelemetryService
from tests.conftest import (
    InMemoryAlertRepository,
    InMemoryGatewayRepository,
    InMemoryTankRepository,
)


@pytest.mark.asyncio
async def test_ingest_reading_persists_live_history_gateway_and_alert(
    tank_repo: InMemoryTankRepository,
    gateway_repo: InMemoryGatewayRepository,
    alert_repo: InMemoryAlertRepository,
    sample_tank: TankResponse,
) -> None:
    await tank_repo.save(sample_tank)
    service = TelemetryService(tank_repo, gateway_repo, AlertService(alert_repo))

    response = await service.ingest_reading(
        TelemetryIngestRequest(
            gatewayId="gw-01",
            tankId="tank-01",
            distanceCm=210.0,  # waterDepth=10 => 5% => CRITICAL
            batteryPct=88.5,
            rssiDbm=-78,
            ts=1_700_000_000_000,
        )
    )

    assert response.status == TankStatus.CRITICAL
    assert response.live.levelPct == 5.0
    assert response.live.liters == 500.0
    assert response.live.lastSeen == 1_700_000_000_000
    assert response.alertCreated is not None

    live = await tank_repo.get_live("tank-01")
    assert live is not None
    assert live.status == TankStatus.CRITICAL

    history = await tank_repo.list_history("tank-01")
    assert len(history) == 1
    assert history[0].ts == 1_700_000_000_000
    assert history[0].levelPct == 5.0

    gateway = await gateway_repo.get("gw-01")
    assert gateway is not None
    assert gateway.status == GatewayStatus.ONLINE
    assert gateway.lastSeen == 1_700_000_000_000


@pytest.mark.asyncio
async def test_ingest_reading_unregistered_tank_raises_not_found(
    tank_repo: InMemoryTankRepository,
    gateway_repo: InMemoryGatewayRepository,
    alert_repo: InMemoryAlertRepository,
) -> None:
    service = TelemetryService(tank_repo, gateway_repo, AlertService(alert_repo))

    with pytest.raises(NotFoundError, match="tank-missing"):
        await service.ingest_reading(
            TelemetryIngestRequest(
                gatewayId="gw-01",
                tankId="tank-missing",
                distanceCm=100.0,
                batteryPct=90.0,
                rssiDbm=-70,
            )
        )
