"""Unit tests for building, tank, and user admin services."""

import pytest
from pydantic import ValidationError

from app.core.exceptions import ConflictError, NotFoundError
from app.schemas.building import BuildingCreate, BuildingUpdate
from app.schemas.common import UserRole
from app.schemas.tank import TankCreate, TankThresholds, TankUpdate
from app.schemas.user import UserUpsertRequest
from app.services.building_service import BuildingService
from app.services.tank_service import TankService
from app.services.user_service import UserService
from tests.conftest import (
    InMemoryBuildingRepository,
    InMemoryTankRepository,
    InMemoryUserRepository,
)


@pytest.mark.asyncio
async def test_building_crud_and_delete_guard(
    building_repo: InMemoryBuildingRepository,
    tank_repo: InMemoryTankRepository,
) -> None:
    b_service = BuildingService(building_repo, tank_repo)
    t_service = TankService(tank_repo, building_repo)

    created = await b_service.create_building(BuildingCreate(buildingId="bld-02", name="Block B"))
    assert created.name == "Block B"

    with pytest.raises(ConflictError):
        await b_service.create_building(BuildingCreate(buildingId="bld-02", name="Dup"))

    updated = await b_service.update_building("bld-02", BuildingUpdate(name="Block B1"))
    assert updated.name == "Block B1"

    await t_service.create_tank(
        TankCreate(
            tankId="tank-02",
            buildingId="bld-02",
            name="B1 Roof Tank",
            heightCm=200.0,
            capacityL=5000.0,
        )
    )

    with pytest.raises(ConflictError, match="assigned"):
        await b_service.delete_building("bld-02")

    await t_service.delete_tank("tank-02")
    await b_service.delete_building("bld-02")

    with pytest.raises(NotFoundError):
        await b_service.get_building("bld-02")


@pytest.mark.asyncio
async def test_tank_creation_requires_existing_building_and_valid_thresholds(
    building_repo: InMemoryBuildingRepository,
    tank_repo: InMemoryTankRepository,
) -> None:
    t_service = TankService(tank_repo, building_repo)

    with pytest.raises(NotFoundError):
        await t_service.create_tank(
            TankCreate(
                tankId="tank-99",
                buildingId="missing-bld",
                name="Ghost Tank",
                heightCm=150.0,
                capacityL=3000.0,
            )
        )

    with pytest.raises(ValidationError):
        TankThresholds(criticalPct=30.0, lowPct=20.0, fullPct=95.0)


@pytest.mark.asyncio
async def test_tank_partial_update_and_user_upsert(
    building_repo: InMemoryBuildingRepository,
    tank_repo: InMemoryTankRepository,
    user_repo: InMemoryUserRepository,
) -> None:
    b_service = BuildingService(building_repo, tank_repo)
    t_service = TankService(tank_repo, building_repo)
    u_service = UserService(user_repo, building_repo)

    await b_service.create_building(BuildingCreate(buildingId="bld-01", name="Block A"))
    await t_service.create_tank(
        TankCreate(
            tankId="tank-01",
            buildingId="bld-01",
            name="Initial Tank",
            heightCm=200.0,
            capacityL=10000.0,
        )
    )

    updated = await t_service.update_tank("tank-01", TankUpdate(capacityL=12000.0))
    assert updated.capacityL == 12000.0
    assert updated.name == "Initial Tank"

    user = await u_service.upsert_user(
        "uid-10",
        UserUpsertRequest(name="Alice", role=UserRole.RESIDENT, buildingId="bld-01"),
    )
    assert user.role == UserRole.RESIDENT
    assert user.buildingId == "bld-01"
