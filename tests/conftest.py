"""Pytest fixtures and in-memory repository fakes for unit and API tests."""

from collections.abc import AsyncIterator
from typing import Any

import httpx
import pytest

from app.api.deps import (
    get_alert_repository,
    get_building_repository,
    get_gateway_repository,
    get_tank_repository,
    get_user_repository,
)
from app.core.config import Settings, get_settings
from app.core.exceptions import AuthenticationError
from app.core.security import TokenVerifier, get_token_verifier
from app.main import create_app
from app.repositories.interfaces import OmitIdAlertPayload
from app.schemas.alert import AlertResponse, AlertSeverity, AlertType
from app.schemas.building import BuildingResponse
from app.schemas.common import UserRole
from app.schemas.tank import TankLiveState, TankResponse, TankThresholds
from app.schemas.telemetry import GatewayResponse, HistoryPoint
from app.schemas.user import UserProfile


class InMemoryBuildingRepository:
    """In-memory fake for BuildingRepositoryProtocol."""

    def __init__(self) -> None:
        self.items: dict[str, BuildingResponse] = {}

    async def get(self, building_id: str) -> BuildingResponse | None:
        return self.items.get(building_id)

    async def list_all(self) -> list[BuildingResponse]:
        return sorted(self.items.values(), key=lambda b: b.buildingId)

    async def save(self, building: BuildingResponse) -> BuildingResponse:
        self.items[building.buildingId] = building
        return building

    async def delete(self, building_id: str) -> None:
        self.items.pop(building_id, None)


class InMemoryTankRepository:
    """In-memory fake for TankRepositoryProtocol."""

    def __init__(self) -> None:
        self.tanks: dict[str, TankResponse] = {}
        self.live: dict[str, TankLiveState] = {}
        self.history: dict[str, dict[int, HistoryPoint]] = {}

    async def get(self, tank_id: str) -> TankResponse | None:
        return self.tanks.get(tank_id)

    async def list_all(self) -> list[TankResponse]:
        return sorted(self.tanks.values(), key=lambda t: t.tankId)

    async def save(self, tank: TankResponse) -> TankResponse:
        self.tanks[tank.tankId] = tank
        return tank

    async def delete(self, tank_id: str) -> None:
        self.tanks.pop(tank_id, None)
        self.live.pop(tank_id, None)
        self.history.pop(tank_id, None)

    async def get_live(self, tank_id: str) -> TankLiveState | None:
        return self.live.get(tank_id)

    async def list_live(self) -> dict[str, TankLiveState]:
        return dict(self.live)

    async def save_live(self, tank_id: str, live: TankLiveState) -> None:
        self.live[tank_id] = live

    async def append_history(self, tank_id: str, point: HistoryPoint) -> None:
        self.history.setdefault(tank_id, {})[point.ts] = point

    async def list_history(self, tank_id: str, limit: int = 100) -> list[HistoryPoint]:
        points = sorted(self.history.get(tank_id, {}).values(), key=lambda p: p.ts)
        return points[-limit:]


class InMemoryAlertRepository:
    """In-memory fake for AlertRepositoryProtocol."""

    def __init__(self) -> None:
        self.items: dict[str, AlertResponse] = {}
        self._counter = 0

    async def get(self, alert_id: str) -> AlertResponse | None:
        return self.items.get(alert_id)

    async def list_all(
        self,
        *,
        tank_id: str | None = None,
        acknowledged: bool | None = None,
    ) -> list[AlertResponse]:
        result: list[AlertResponse] = []
        for alert in self.items.values():
            if tank_id is not None and alert.tankId != tank_id:
                continue
            if acknowledged is not None and alert.acknowledged != acknowledged:
                continue
            result.append(alert)
        return sorted(result, key=lambda a: a.ts, reverse=True)

    async def create(self, alert: OmitIdAlertPayload) -> AlertResponse:
        self._counter += 1
        alert_id = f"alert-{self._counter:04d}"
        created = AlertResponse(
            alertId=alert_id,
            tankId=alert.tankId,
            type=AlertType(alert.type),
            severity=AlertSeverity(alert.severity),
            message=alert.message,
            ts=alert.ts,
            acknowledged=alert.acknowledged,
        )
        self.items[alert_id] = created
        return created

    async def set_acknowledged(self, alert_id: str, acknowledged: bool) -> None:
        existing = self.items[alert_id]
        self.items[alert_id] = existing.model_copy(update={"acknowledged": acknowledged})


class InMemoryGatewayRepository:
    """In-memory fake for GatewayRepositoryProtocol."""

    def __init__(self) -> None:
        self.items: dict[str, GatewayResponse] = {}

    async def get(self, gateway_id: str) -> GatewayResponse | None:
        return self.items.get(gateway_id)

    async def list_all(self) -> list[GatewayResponse]:
        return sorted(self.items.values(), key=lambda g: g.gatewayId)

    async def save(self, gateway: GatewayResponse) -> GatewayResponse:
        self.items[gateway.gatewayId] = gateway
        return gateway


class InMemoryUserRepository:
    """In-memory fake for UserRepositoryProtocol."""

    def __init__(self) -> None:
        self.items: dict[str, UserProfile] = {}

    async def get(self, uid: str) -> UserProfile | None:
        return self.items.get(uid)

    async def list_all(self) -> list[UserProfile]:
        return sorted(self.items.values(), key=lambda u: u.uid)

    async def save(self, user: UserProfile) -> UserProfile:
        self.items[user.uid] = user
        return user


@pytest.fixture
def building_repo() -> InMemoryBuildingRepository:
    """Return an empty in-memory building repository."""
    return InMemoryBuildingRepository()


@pytest.fixture
def tank_repo() -> InMemoryTankRepository:
    """Return an empty in-memory tank repository."""
    return InMemoryTankRepository()


@pytest.fixture
def alert_repo() -> InMemoryAlertRepository:
    """Return an empty in-memory alert repository."""
    return InMemoryAlertRepository()


@pytest.fixture
def gateway_repo() -> InMemoryGatewayRepository:
    """Return an empty in-memory gateway repository."""
    return InMemoryGatewayRepository()


@pytest.fixture
def user_repo() -> InMemoryUserRepository:
    """Return an empty in-memory user repository."""
    return InMemoryUserRepository()


@pytest.fixture
def test_settings() -> Settings:
    """Provide isolated test settings with known gateway API keys."""
    return Settings(
        app_name="AquaLora Test",
        app_env="test",
        log_level="WARNING",
        device_api_keys="test-gw-key-1,test-gw-key-2",
        firebase_database_url="https://aqualora-test.firebaseio.com",
    )


@pytest.fixture
def sample_tank() -> TankResponse:
    """Provide a standard 200cm / 10000L tank with 20cm sensor offset."""
    return TankResponse(
        tankId="tank-01",
        buildingId="bld-01",
        name="Block A Overhead Tank",
        heightCm=200.0,
        capacityL=10000.0,
        sensorOffsetCm=20.0,
        thresholds=TankThresholds(lowPct=25.0, criticalPct=10.0, fullPct=95.0),
    )


@pytest.fixture
async def seeded_repos(
    building_repo: InMemoryBuildingRepository,
    tank_repo: InMemoryTankRepository,
    user_repo: InMemoryUserRepository,
    sample_tank: TankResponse,
) -> dict[str, Any]:
    """Seed one building, one tank, an admin user, and a resident user."""
    await building_repo.save(BuildingResponse(buildingId="bld-01", name="Block A"))
    await tank_repo.save(sample_tank)
    await user_repo.save(
        UserProfile(uid="admin-1", name="Society Admin", role=UserRole.ADMIN, buildingId=None)
    )
    await user_repo.save(
        UserProfile(
            uid="resident-1",
            name="Resident User",
            role=UserRole.RESIDENT,
            buildingId="bld-01",
        )
    )
    return {"building_id": "bld-01", "tank_id": "tank-01"}


@pytest.fixture
async def api_client(
    test_settings: Settings,
    building_repo: InMemoryBuildingRepository,
    tank_repo: InMemoryTankRepository,
    alert_repo: InMemoryAlertRepository,
    gateway_repo: InMemoryGatewayRepository,
    user_repo: InMemoryUserRepository,
    seeded_repos: dict[str, Any],
) -> AsyncIterator[httpx.AsyncClient]:
    """Provide an httpx AsyncClient wired to the FastAPI app with in-memory fakes."""
    app = create_app(test_settings)

    def _fake_verifier() -> TokenVerifier:
        def _verify(token: str) -> dict[str, Any]:
            if token == "admin-token":
                return {"uid": "admin-1", "email": "admin@aqualora.local"}
            if token == "resident-token":
                return {"uid": "resident-1", "email": "resident@aqualora.local"}
            raise AuthenticationError("Invalid or expired Firebase ID token.")

        return _verify

    app.dependency_overrides[get_settings] = lambda: test_settings
    app.dependency_overrides[get_building_repository] = lambda: building_repo
    app.dependency_overrides[get_tank_repository] = lambda: tank_repo
    app.dependency_overrides[get_alert_repository] = lambda: alert_repo
    app.dependency_overrides[get_gateway_repository] = lambda: gateway_repo
    app.dependency_overrides[get_user_repository] = lambda: user_repo
    app.dependency_overrides[get_token_verifier] = _fake_verifier

    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
        yield client
