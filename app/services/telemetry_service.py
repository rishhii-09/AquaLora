"""Telemetry ingestion service orchestrating calculation, persistence, and alerts."""

from app.core.exceptions import NotFoundError
from app.core.logging import get_logger
from app.repositories.interfaces import GatewayRepositoryProtocol, TankRepositoryProtocol
from app.schemas.common import GatewayStatus
from app.schemas.tank import TankLiveState
from app.schemas.telemetry import (
    GatewayResponse,
    HistoryPoint,
    TelemetryIngestRequest,
    TelemetryIngestResponse,
)
from app.services.alert_service import AlertService
from app.services.gateway_service import current_utc_ms
from app.services.tank_calculator import compute_tank_metrics

logger = get_logger(__name__)


class TelemetryService:
    """Coordinates tank metric calculation, RTDB writes, gateway status, and alerts."""

    def __init__(
        self,
        tank_repo: TankRepositoryProtocol,
        gateway_repo: GatewayRepositoryProtocol,
        alert_service: AlertService,
    ) -> None:
        self._tank_repo = tank_repo
        self._gateway_repo = gateway_repo
        self._alert_service = alert_service

    async def ingest_reading(self, payload: TelemetryIngestRequest) -> TelemetryIngestResponse:
        """Process an incoming gateway reading and persist live, history, gateway, and alerts."""
        tank = await self._tank_repo.get(payload.tankId)
        if tank is None:
            raise NotFoundError(f"Tank '{payload.tankId}' is not registered.")

        metrics = compute_tank_metrics(payload.distanceCm, tank)
        ts = payload.ts if payload.ts is not None else current_utc_ms()

        live_state = TankLiveState(
            distanceCm=round(payload.distanceCm, 2),
            levelPct=metrics.level_pct,
            liters=metrics.liters,
            status=metrics.status,
            batteryPct=round(payload.batteryPct, 2),
            rssiDbm=payload.rssiDbm,
            lastSeen=ts,
        )
        await self._tank_repo.save_live(tank.tankId, live_state)
        await self._tank_repo.append_history(
            tank.tankId,
            HistoryPoint(ts=ts, levelPct=metrics.level_pct, liters=metrics.liters),
        )
        await self._gateway_repo.save(
            GatewayResponse(
                gatewayId=payload.gatewayId,
                lastSeen=ts,
                status=GatewayStatus.ONLINE,
            )
        )

        created_alerts = await self._alert_service.evaluate_telemetry_alerts(
            tank=tank,
            status=metrics.status,
            level_pct=metrics.level_pct,
            battery_pct=payload.batteryPct,
            ts=ts,
        )

        logger.info(
            "Ingested telemetry tank='%s' gateway='%s' level=%.2f%% status=%s",
            tank.tankId,
            payload.gatewayId,
            metrics.level_pct,
            metrics.status.value,
        )

        return TelemetryIngestResponse(
            tankId=tank.tankId,
            gatewayId=payload.gatewayId,
            live=live_state,
            status=metrics.status,
            alertCreated=created_alerts[0].alertId if created_alerts else None,
        )
