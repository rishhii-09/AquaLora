"""FastAPI dependency injection providers for repositories, services, and auth."""

from typing import Annotated

from fastapi import Depends

from app.core.config import Settings, get_settings
from app.core.exceptions import AuthorizationError
from app.core.security import (
    AuthenticatedUser,
    TokenVerifier,
    extract_bearer_token,
    get_token_verifier,
)
from app.repositories.alert_repo import FirebaseAlertRepository
from app.repositories.building_repo import FirebaseBuildingRepository
from app.repositories.gateway_repo import FirebaseGatewayRepository
from app.repositories.interfaces import (
    AlertRepositoryProtocol,
    BuildingRepositoryProtocol,
    GatewayRepositoryProtocol,
    TankRepositoryProtocol,
    UserRepositoryProtocol,
)
from app.repositories.tank_repo import FirebaseTankRepository
from app.repositories.user_repo import FirebaseUserRepository
from app.schemas.common import UserRole
from app.services.alert_service import AlertService
from app.services.building_service import BuildingService
from app.services.gateway_service import GatewayService
from app.services.tank_service import TankService
from app.services.telemetry_service import TelemetryService
from app.services.user_service import UserService


def get_building_repository(
    settings: Annotated[Settings, Depends(get_settings)],
) -> BuildingRepositoryProtocol:
    """Provide the building repository instance."""
    return FirebaseBuildingRepository(settings)


def get_tank_repository(
    settings: Annotated[Settings, Depends(get_settings)],
) -> TankRepositoryProtocol:
    """Provide the tank repository instance."""
    return FirebaseTankRepository(settings)


def get_alert_repository(
    settings: Annotated[Settings, Depends(get_settings)],
) -> AlertRepositoryProtocol:
    """Provide the alert repository instance."""
    return FirebaseAlertRepository(settings)


def get_gateway_repository(
    settings: Annotated[Settings, Depends(get_settings)],
) -> GatewayRepositoryProtocol:
    """Provide the gateway repository instance."""
    return FirebaseGatewayRepository(settings)


def get_user_repository(
    settings: Annotated[Settings, Depends(get_settings)],
) -> UserRepositoryProtocol:
    """Provide the user repository instance."""
    return FirebaseUserRepository(settings)


def get_alert_service(
    alert_repo: Annotated[AlertRepositoryProtocol, Depends(get_alert_repository)],
) -> AlertService:
    """Provide the alert service instance."""
    return AlertService(alert_repo)


def get_building_service(
    building_repo: Annotated[BuildingRepositoryProtocol, Depends(get_building_repository)],
    tank_repo: Annotated[TankRepositoryProtocol, Depends(get_tank_repository)],
) -> BuildingService:
    """Provide the building service instance."""
    return BuildingService(building_repo, tank_repo)


def get_tank_service(
    tank_repo: Annotated[TankRepositoryProtocol, Depends(get_tank_repository)],
    building_repo: Annotated[BuildingRepositoryProtocol, Depends(get_building_repository)],
) -> TankService:
    """Provide the tank service instance."""
    return TankService(tank_repo, building_repo)


def get_gateway_service(
    gateway_repo: Annotated[GatewayRepositoryProtocol, Depends(get_gateway_repository)],
) -> GatewayService:
    """Provide the gateway service instance."""
    return GatewayService(gateway_repo)


def get_telemetry_service(
    tank_repo: Annotated[TankRepositoryProtocol, Depends(get_tank_repository)],
    gateway_repo: Annotated[GatewayRepositoryProtocol, Depends(get_gateway_repository)],
    alert_service: Annotated[AlertService, Depends(get_alert_service)],
) -> TelemetryService:
    """Provide the telemetry ingestion service instance."""
    return TelemetryService(tank_repo, gateway_repo, alert_service)


def get_user_service(
    user_repo: Annotated[UserRepositoryProtocol, Depends(get_user_repository)],
    building_repo: Annotated[BuildingRepositoryProtocol, Depends(get_building_repository)],
) -> UserService:
    """Provide the user service instance."""
    return UserService(user_repo, building_repo)


async def require_admin_user(
    token: Annotated[str, Depends(extract_bearer_token)],
    verifier: Annotated[TokenVerifier, Depends(get_token_verifier)],
    user_repo: Annotated[UserRepositoryProtocol, Depends(get_user_repository)],
) -> AuthenticatedUser:
    """Verify a Firebase ID token and confirm the user holds the admin role in RTDB."""
    claims = verifier(token)
    uid = str(claims.get("uid") or claims.get("sub") or "")
    if not uid:
        raise AuthorizationError("Authenticated token is missing a subject UID.")

    profile = await user_repo.get(uid)
    if profile is None or profile.role != UserRole.ADMIN:
        raise AuthorizationError("Admin privileges are required for this action.")

    return AuthenticatedUser(
        uid=uid,
        email=claims.get("email"),
        name=profile.name,
        role=profile.role.value,
        buildingId=profile.buildingId,
    )
