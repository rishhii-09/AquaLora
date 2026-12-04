"""Alert evaluation, creation, deduplication, and acknowledgement logic."""

from dataclasses import dataclass

from app.core.exceptions import NotFoundError
from app.core.logging import get_logger
from app.repositories.interfaces import AlertRepositoryProtocol
from app.schemas.alert import AlertResponse, AlertSeverity, AlertType
from app.schemas.common import TankStatus
from app.schemas.tank import TankResponse

logger = get_logger(__name__)

LOW_BATTERY_THRESHOLD_PCT = 15.0


@dataclass(frozen=True)
class NewAlertPayload:
    """Internal alert payload prior to repository persistence."""

    tankId: str
    type: str
    severity: str
    message: str
    ts: int
    acknowledged: bool = False


class AlertService:
    """Manages alert generation and admin acknowledgement."""

    def __init__(self, alert_repo: AlertRepositoryProtocol) -> None:
        self._alert_repo = alert_repo

    async def list_alerts(
        self,
        *,
        tank_id: str | None = None,
        acknowledged: bool | None = None,
    ) -> list[AlertResponse]:
        """List alerts optionally filtered by tankId and acknowledgement flag."""
        return await self._alert_repo.list_all(
            tank_id=tank_id,
            acknowledged=acknowledged,
        )

    async def acknowledge_alert(
        self,
        alert_id: str,
        *,
        acknowledged: bool = True,
    ) -> AlertResponse:
        """Mark an existing alert as acknowledged or unacknowledged."""
        existing = await self._alert_repo.get(alert_id)
        if existing is None:
            raise NotFoundError(f"Alert '{alert_id}' was not found.")

        await self._alert_repo.set_acknowledged(alert_id, acknowledged)
        updated = existing.model_copy(update={"acknowledged": acknowledged})
        logger.info("Alert '%s' acknowledged=%s", alert_id, acknowledged)
        return updated

    async def evaluate_telemetry_alerts(
        self,
        *,
        tank: TankResponse,
        status: TankStatus,
        level_pct: float,
        battery_pct: float,
        ts: int,
    ) -> list[AlertResponse]:
        """Evaluate tank status and battery telemetry, creating deduplicated alerts."""
        candidates: list[tuple[AlertType, AlertSeverity, str]] = []

        if status == TankStatus.CRITICAL:
            candidates.append(
                (
                    AlertType.TANK_CRITICAL,
                    AlertSeverity.CRITICAL,
                    f"Tank '{tank.name}' is CRITICAL at {level_pct:.1f}%.",
                )
            )
        elif status == TankStatus.LOW:
            candidates.append(
                (
                    AlertType.TANK_LOW,
                    AlertSeverity.WARNING,
                    f"Tank '{tank.name}' is LOW at {level_pct:.1f}%.",
                )
            )
        elif status == TankStatus.FULL:
            candidates.append(
                (
                    AlertType.TANK_FULL,
                    AlertSeverity.INFO,
                    f"Tank '{tank.name}' is FULL at {level_pct:.1f}%.",
                )
            )

        if battery_pct <= LOW_BATTERY_THRESHOLD_PCT:
            candidates.append(
                (
                    AlertType.LOW_BATTERY,
                    AlertSeverity.WARNING,
                    f"Sensor battery on '{tank.name}' is low ({battery_pct:.1f}%).",
                )
            )

        if not candidates:
            return []

        active_alerts = await self._alert_repo.list_all(
            tank_id=tank.tankId,
            acknowledged=False,
        )
        active_types = {alert.type for alert in active_alerts}

        created: list[AlertResponse] = []
        for alert_type, severity, message in candidates:
            if alert_type in active_types:
                logger.debug(
                    "Skipping duplicate unacknowledged alert %s for tank '%s'",
                    alert_type.value,
                    tank.tankId,
                )
                continue

            alert = await self._alert_repo.create(
                NewAlertPayload(
                    tankId=tank.tankId,
                    type=alert_type.value,
                    severity=severity.value,
                    message=message,
                    ts=ts,
                    acknowledged=False,
                )
            )
            created.append(alert)
            logger.info(
                "Created alert '%s' (%s) for tank '%s'",
                alert.alertId,
                alert.type.value,
                tank.tankId,
            )

        return created
