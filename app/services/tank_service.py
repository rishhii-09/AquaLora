"""Water tank configuration and query service."""

from app.core.exceptions import ConflictError, NotFoundError
from app.core.logging import get_logger
from app.repositories.interfaces import BuildingRepositoryProtocol, TankRepositoryProtocol
from app.schemas.tank import TankCreate, TankLiveState, TankResponse, TankUpdate
from app.schemas.telemetry import HistoryPoint

logger = get_logger(__name__)


class TankService:
    """Handles tank administration and live/history state queries."""

    def __init__(
        self,
        tank_repo: TankRepositoryProtocol,
        building_repo: BuildingRepositoryProtocol,
    ) -> None:
        self._tank_repo = tank_repo
        self._building_repo = building_repo

    async def list_tanks(self) -> list[TankResponse]:
        """Return all configured water tanks."""
        return await self._tank_repo.list_all()

    async def get_tank(self, tank_id: str) -> TankResponse:
        """Return a tank configuration by ID or raise NotFoundError."""
        tank = await self._tank_repo.get(tank_id)
        if tank is None:
            raise NotFoundError(f"Tank '{tank_id}' was not found.")
        return tank

    async def create_tank(self, payload: TankCreate) -> TankResponse:
        """Create a new tank linked to an existing building."""
        building = await self._building_repo.get(payload.buildingId)
        if building is None:
            raise NotFoundError(f"Building '{payload.buildingId}' was not found.")

        existing = await self._tank_repo.get(payload.tankId)
        if existing is not None:
            raise ConflictError(f"Tank '{payload.tankId}' already exists.")

        tank = TankResponse(**payload.model_dump())
        saved = await self._tank_repo.save(tank)
        logger.info("Created tank '%s' in building '%s'", saved.tankId, saved.buildingId)
        return saved

    async def update_tank(self, tank_id: str, payload: TankUpdate) -> TankResponse:
        """Partially update a tank configuration."""
        existing = await self.get_tank(tank_id)
        updates = payload.model_dump(exclude_unset=True, exclude_none=True)

        if "buildingId" in updates:
            building = await self._building_repo.get(updates["buildingId"])
            if building is None:
                raise NotFoundError(f"Building '{updates['buildingId']}' was not found.")

        updated = existing.model_copy(update=updates)
        saved = await self._tank_repo.save(updated)
        logger.info("Updated tank '%s'", saved.tankId)
        return saved

    async def delete_tank(self, tank_id: str) -> None:
        """Delete a tank configuration along with its live state and history."""
        await self.get_tank(tank_id)
        await self._tank_repo.delete(tank_id)
        logger.info("Deleted tank '%s'", tank_id)

    async def get_live_state(self, tank_id: str) -> TankLiveState:
        """Return the latest live telemetry snapshot for a tank."""
        await self.get_tank(tank_id)
        live = await self._tank_repo.get_live(tank_id)
        if live is None:
            raise NotFoundError(f"No live telemetry recorded yet for tank '{tank_id}'.")
        return live

    async def list_live_states(self) -> dict[str, TankLiveState]:
        """Return live telemetry snapshots for all tanks with readings."""
        return await self._tank_repo.list_live()

    async def get_history(self, tank_id: str, limit: int = 100) -> list[HistoryPoint]:
        """Return recent raw historical points for a tank."""
        await self.get_tank(tank_id)
        return await self._tank_repo.list_history(tank_id, limit=limit)
