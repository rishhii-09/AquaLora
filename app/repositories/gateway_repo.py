"""Firebase RTDB repository for gateways/{gwId}."""

from app.repositories.base import FirebaseRTDBRepository
from app.schemas.common import GatewayStatus
from app.schemas.telemetry import GatewayResponse


class FirebaseGatewayRepository(FirebaseRTDBRepository):
    """Persists gateway status records in Firebase RTDB under gateways/{gwId}."""

    async def get(self, gateway_id: str) -> GatewayResponse | None:
        """Fetch a gateway record by ID."""
        data = await super().get(f"gateways/{gateway_id}")
        if not isinstance(data, dict):
            return None
        return GatewayResponse(
            gatewayId=gateway_id,
            lastSeen=int(data["lastSeen"]),
            status=GatewayStatus(str(data["status"])),
        )

    async def list_all(self) -> list[GatewayResponse]:
        """Return all gateway records sorted by gatewayId."""
        raw = await super().get("gateways")
        if not isinstance(raw, dict):
            return []
        gateways = [
            GatewayResponse(
                gatewayId=str(gid),
                lastSeen=int(payload["lastSeen"]),
                status=GatewayStatus(str(payload["status"])),
            )
            for gid, payload in raw.items()
            if isinstance(payload, dict)
        ]
        return sorted(gateways, key=lambda g: g.gatewayId)

    async def save(self, gateway: GatewayResponse) -> GatewayResponse:
        """Upsert a gateway record at gateways/{gwId}."""
        await super().set(
            f"gateways/{gateway.gatewayId}",
            {
                "lastSeen": gateway.lastSeen,
                "status": gateway.status.value,
            },
        )
        return gateway
