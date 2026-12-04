"""Firebase RTDB repository for alerts/{alertId}."""

from app.repositories.base import FirebaseRTDBRepository
from app.repositories.interfaces import OmitIdAlertPayload
from app.schemas.alert import AlertResponse, AlertSeverity, AlertType


class FirebaseAlertRepository(FirebaseRTDBRepository):
    """Persists alerts in Firebase RTDB under alerts/{alertId}."""

    async def get(self, alert_id: str) -> AlertResponse | None:
        """Fetch a single alert by ID, or return None if absent."""
        data = await super().get(f"alerts/{alert_id}")
        if not isinstance(data, dict):
            return None
        return self._to_alert_response(alert_id, data)

    async def list_all(
        self,
        *,
        tank_id: str | None = None,
        acknowledged: bool | None = None,
    ) -> list[AlertResponse]:
        """List alerts optionally filtered by tankId and acknowledgement status."""
        raw = await super().get("alerts")
        if not isinstance(raw, dict):
            return []

        alerts: list[AlertResponse] = []
        for aid, payload in raw.items():
            if not isinstance(payload, dict):
                continue
            alert = self._to_alert_response(str(aid), payload)
            if tank_id is not None and alert.tankId != tank_id:
                continue
            if acknowledged is not None and alert.acknowledged != acknowledged:
                continue
            alerts.append(alert)

        return sorted(alerts, key=lambda a: a.ts, reverse=True)

    async def create(self, alert: OmitIdAlertPayload) -> AlertResponse:
        """Push a new alert into RTDB and return it with its generated alertId."""
        payload = {
            "tankId": alert.tankId,
            "type": str(alert.type),
            "severity": str(alert.severity),
            "message": alert.message,
            "ts": alert.ts,
            "acknowledged": alert.acknowledged,
        }
        alert_id = await super().push("alerts", payload)
        return AlertResponse(
            alertId=alert_id,
            tankId=alert.tankId,
            type=AlertType(alert.type),
            severity=AlertSeverity(alert.severity),
            message=alert.message,
            ts=alert.ts,
            acknowledged=alert.acknowledged,
        )

    async def set_acknowledged(self, alert_id: str, acknowledged: bool) -> None:
        """Update the acknowledged flag on an existing alert."""
        await super().update(f"alerts/{alert_id}", {"acknowledged": acknowledged})

    @staticmethod
    def _to_alert_response(alert_id: str, data: dict[str, object]) -> AlertResponse:
        return AlertResponse.model_validate({"alertId": alert_id, **data})
