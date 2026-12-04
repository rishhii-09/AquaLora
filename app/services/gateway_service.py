"""Gateway heartbeat and monitoring service."""

import time

from app.core.exceptions import NotFoundError
from app.core.logging import get_logger
from app.repositories.interfaces import GatewayRepositoryProtocol
from app.schemas.telemetry import GatewayHeartbeatRequest, GatewayResponse

logger = get_logger(__name__)


def current_utc_ms() -> int:
    """Return the current UTC timestamp in Unix epoch milliseconds."""
    return int(time.time() * 1000)


class GatewayService:
    """Manages LoRa gateway registration, heartbeats, and queries."""

    def __init__(self, gateway_repo: GatewayRepositoryProtocol) -> None:
        self._gateway_repo = gateway_repo

    async def list_gateways(self) -> list[GatewayResponse]:
        """Return all known gateways."""
        return await self._gateway_repo.list_all()

    async def get_gateway(self, gateway_id: str) -> GatewayResponse:
        """Return a gateway status record or raise NotFoundError."""
        gateway = await self._gateway_repo.get(gateway_id)
        if gateway is None:
            raise NotFoundError(f"Gateway '{gateway_id}' was not found.")
        return gateway

    async def record_heartbeat(
        self,
        gateway_id: str,
        payload: GatewayHeartbeatRequest,
    ) -> GatewayResponse:
        """Record a gateway heartbeat and update its lastSeen timestamp."""
        ts = payload.ts if payload.ts is not None else current_utc_ms()
        record = GatewayResponse(
            gatewayId=gateway_id,
            lastSeen=ts,
            status=payload.status,
        )
        saved = await self._gateway_repo.save(record)
        logger.debug("Gateway '%s' heartbeat status=%s ts=%s", gateway_id, saved.status.value, ts)
        return saved
