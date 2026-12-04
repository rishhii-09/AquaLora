"""Admin API router for Flutter admin actions (Firebase ID token + admin role)."""

from typing import Annotated

from fastapi import APIRouter, Depends, Query, Response, status

from app.api.deps import (
    get_alert_service,
    get_building_service,
    get_gateway_service,
    get_tank_service,
    get_user_service,
    require_admin_user,
)
from app.schemas.alert import AlertAcknowledgeRequest, AlertResponse
from app.schemas.building import BuildingCreate, BuildingResponse, BuildingUpdate
from app.schemas.tank import TankCreate, TankLiveState, TankResponse, TankUpdate
from app.schemas.telemetry import GatewayResponse, HistoryPoint
from app.schemas.user import UserProfile, UserUpsertRequest
from app.services.alert_service import AlertService
from app.services.building_service import BuildingService
from app.services.gateway_service import GatewayService
from app.services.tank_service import TankService
from app.services.user_service import UserService

router = APIRouter(
    prefix="/admin",
    tags=["Admin"],
    dependencies=[Depends(require_admin_user)],
)


@router.get("/buildings", response_model=list[BuildingResponse])
async def list_buildings(
    building_service: Annotated[BuildingService, Depends(get_building_service)],
) -> list[BuildingResponse]:
    """List all registered society buildings."""
    return await building_service.list_buildings()


@router.post(
    "/buildings",
    response_model=BuildingResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_building(
    payload: BuildingCreate,
    building_service: Annotated[BuildingService, Depends(get_building_service)],
) -> BuildingResponse:
    """Create a new residential building."""
    return await building_service.create_building(payload)


@router.get("/buildings/{building_id}", response_model=BuildingResponse)
async def get_building(
    building_id: str,
    building_service: Annotated[BuildingService, Depends(get_building_service)],
) -> BuildingResponse:
    """Get a building by ID."""
    return await building_service.get_building(building_id)


@router.patch("/buildings/{building_id}", response_model=BuildingResponse)
async def update_building(
    building_id: str,
    payload: BuildingUpdate,
    building_service: Annotated[BuildingService, Depends(get_building_service)],
) -> BuildingResponse:
    """Update a building's metadata."""
    return await building_service.update_building(building_id, payload)


@router.delete(
    "/buildings/{building_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def delete_building(
    building_id: str,
    building_service: Annotated[BuildingService, Depends(get_building_service)],
) -> Response:
    """Delete a building when no tanks are assigned to it."""
    await building_service.delete_building(building_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/tanks", response_model=list[TankResponse])
async def list_tanks(
    tank_service: Annotated[TankService, Depends(get_tank_service)],
) -> list[TankResponse]:
    """List all configured water tanks."""
    return await tank_service.list_tanks()


@router.post(
    "/tanks",
    response_model=TankResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_tank(
    payload: TankCreate,
    tank_service: Annotated[TankService, Depends(get_tank_service)],
) -> TankResponse:
    """Create a new water tank configuration."""
    return await tank_service.create_tank(payload)


@router.get("/tanks/{tank_id}", response_model=TankResponse)
async def get_tank(
    tank_id: str,
    tank_service: Annotated[TankService, Depends(get_tank_service)],
) -> TankResponse:
    """Get a tank configuration by ID."""
    return await tank_service.get_tank(tank_id)


@router.patch("/tanks/{tank_id}", response_model=TankResponse)
async def update_tank(
    tank_id: str,
    payload: TankUpdate,
    tank_service: Annotated[TankService, Depends(get_tank_service)],
) -> TankResponse:
    """Update a tank configuration."""
    return await tank_service.update_tank(tank_id, payload)


@router.delete(
    "/tanks/{tank_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def delete_tank(
    tank_id: str,
    tank_service: Annotated[TankService, Depends(get_tank_service)],
) -> Response:
    """Delete a tank and its live/history records."""
    await tank_service.delete_tank(tank_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/tanks/{tank_id}/live", response_model=TankLiveState)
async def get_tank_live(
    tank_id: str,
    tank_service: Annotated[TankService, Depends(get_tank_service)],
) -> TankLiveState:
    """Get the latest live telemetry state for a tank."""
    return await tank_service.get_live_state(tank_id)


@router.get("/tanks/{tank_id}/history", response_model=list[HistoryPoint])
async def get_tank_history(
    tank_id: str,
    tank_service: Annotated[TankService, Depends(get_tank_service)],
    limit: Annotated[int, Query(ge=1, le=1000)] = 100,
) -> list[HistoryPoint]:
    """Get historical water level points for a tank."""
    return await tank_service.get_history(tank_id, limit=limit)


@router.get("/alerts", response_model=list[AlertResponse])
async def list_alerts(
    alert_service: Annotated[AlertService, Depends(get_alert_service)],
    tank_id: Annotated[str | None, Query()] = None,
    acknowledged: Annotated[bool | None, Query()] = None,
) -> list[AlertResponse]:
    """List alerts optionally filtered by tank ID and acknowledgement status."""
    return await alert_service.list_alerts(tank_id=tank_id, acknowledged=acknowledged)


@router.patch("/alerts/{alert_id}/acknowledge", response_model=AlertResponse)
async def acknowledge_alert(
    alert_id: str,
    payload: AlertAcknowledgeRequest,
    alert_service: Annotated[AlertService, Depends(get_alert_service)],
) -> AlertResponse:
    """Acknowledge or unacknowledge an alert."""
    return await alert_service.acknowledge_alert(
        alert_id,
        acknowledged=payload.acknowledged,
    )


@router.get("/gateways", response_model=list[GatewayResponse])
async def list_gateways(
    gateway_service: Annotated[GatewayService, Depends(get_gateway_service)],
) -> list[GatewayResponse]:
    """List all registered gateways and their lastSeen status."""
    return await gateway_service.list_gateways()


@router.get("/gateways/{gateway_id}", response_model=GatewayResponse)
async def get_gateway(
    gateway_id: str,
    gateway_service: Annotated[GatewayService, Depends(get_gateway_service)],
) -> GatewayResponse:
    """Get status details for a single gateway."""
    return await gateway_service.get_gateway(gateway_id)


@router.get("/users", response_model=list[UserProfile])
async def list_users(
    user_service: Annotated[UserService, Depends(get_user_service)],
) -> list[UserProfile]:
    """List all user profiles and roles stored in RTDB."""
    return await user_service.list_users()


@router.put("/users/{uid}", response_model=UserProfile)
async def upsert_user(
    uid: str,
    payload: UserUpsertRequest,
    user_service: Annotated[UserService, Depends(get_user_service)],
) -> UserProfile:
    """Create or update a user's profile, role, and building assignment."""
    return await user_service.upsert_user(uid, payload)
