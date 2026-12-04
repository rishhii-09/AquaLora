"""Device telemetry ingestion and gateway heartbeat router (X-API-Key protected)."""

from typing import Annotated

from fastapi import APIRouter, Depends

from app.api.deps import get_gateway_service, get_telemetry_service
from app.core.security import verify_device_api_key
from app.schemas.telemetry import (
    GatewayHeartbeatRequest,
    GatewayResponse,
    TelemetryIngestRequest,
    TelemetryIngestResponse,
)
from app.services.gateway_service import GatewayService
from app.services.telemetry_service import TelemetryService

router = APIRouter(
    tags=["Telemetry"],
    dependencies=[Depends(verify_device_api_key)],
)


@router.post("/telemetry", response_model=TelemetryIngestResponse)
async def ingest_telemetry(
    payload: TelemetryIngestRequest,
    telemetry_service: Annotated[TelemetryService, Depends(get_telemetry_service)],
) -> TelemetryIngestResponse:
    """Ingest a water tank ultrasonic reading forwarded by a LoRa gateway or simulator."""
    return await telemetry_service.ingest_reading(payload)


@router.post("/gateways/{gateway_id}/heartbeat", response_model=GatewayResponse)
async def gateway_heartbeat(
    gateway_id: str,
    payload: GatewayHeartbeatRequest,
    gateway_service: Annotated[GatewayService, Depends(get_gateway_service)],
) -> GatewayResponse:
    """Record a heartbeat from a LoRa gateway."""
    return await gateway_service.record_heartbeat(gateway_id, payload)
