"""Building management service for admin operations."""

from app.core.exceptions import ConflictError, NotFoundError
from app.core.logging import get_logger
from app.repositories.interfaces import BuildingRepositoryProtocol, TankRepositoryProtocol
from app.schemas.building import BuildingCreate, BuildingResponse, BuildingUpdate

logger = get_logger(__name__)


class BuildingService:
    """Handles CRUD operations for residential society buildings."""

    def __init__(
        self,
        building_repo: BuildingRepositoryProtocol,
        tank_repo: TankRepositoryProtocol,
    ) -> None:
        self._building_repo = building_repo
        self._tank_repo = tank_repo

    async def list_buildings(self) -> list[BuildingResponse]:
        """Return all registered buildings."""
        return await self._building_repo.list_all()

    async def get_building(self, building_id: str) -> BuildingResponse:
        """Return a building by ID or raise NotFoundError."""
        building = await self._building_repo.get(building_id)
        if building is None:
            raise NotFoundError(f"Building '{building_id}' was not found.")
        return building

    async def create_building(self, payload: BuildingCreate) -> BuildingResponse:
        """Register a new building, failing if the ID already exists."""
        existing = await self._building_repo.get(payload.buildingId)
        if existing is not None:
            raise ConflictError(f"Building '{payload.buildingId}' already exists.")

        building = BuildingResponse(buildingId=payload.buildingId, name=payload.name)
        saved = await self._building_repo.save(building)
        logger.info("Created building '%s' (%s)", saved.buildingId, saved.name)
        return saved

    async def update_building(
        self,
        building_id: str,
        payload: BuildingUpdate,
    ) -> BuildingResponse:
        """Update an existing building's metadata."""
        existing = await self.get_building(building_id)
        updated = existing.model_copy(update={"name": payload.name})
        saved = await self._building_repo.save(updated)
        logger.info("Updated building '%s'", saved.buildingId)
        return saved

    async def delete_building(self, building_id: str) -> None:
        """Delete a building if no tanks are currently assigned to it."""
        await self.get_building(building_id)
        tanks = await self._tank_repo.list_all()
        assigned_tanks = [t.tankId for t in tanks if t.buildingId == building_id]
        if assigned_tanks:
            raise ConflictError(
                f"Cannot delete building '{building_id}' while tanks {assigned_tanks} "
                "are assigned to it."
            )

        await self._building_repo.delete(building_id)
        logger.info("Deleted building '%s'", building_id)
