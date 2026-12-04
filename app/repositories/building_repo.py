"""Firebase RTDB repository for buildings/{buildingId}."""

from app.repositories.base import FirebaseRTDBRepository
from app.schemas.building import BuildingResponse


class FirebaseBuildingRepository(FirebaseRTDBRepository):
    """Persists building entities in Firebase RTDB under buildings/{buildingId}."""

    async def get(self, building_id: str) -> BuildingResponse | None:
        """Fetch a building by ID, or return None if absent."""
        data = await self.get_raw(building_id)
        if not isinstance(data, dict):
            return None
        return BuildingResponse(buildingId=building_id, name=str(data["name"]))

    async def get_raw(self, building_id: str) -> object:
        """Read the raw dict for a building node."""
        return await super().get(f"buildings/{building_id}")

    async def list_all(self) -> list[BuildingResponse]:
        """Return all buildings sorted by buildingId."""
        raw = await super().get("buildings")
        if not isinstance(raw, dict):
            return []
        buildings = [
            BuildingResponse(buildingId=str(bid), name=str(payload["name"]))
            for bid, payload in raw.items()
            if isinstance(payload, dict) and "name" in payload
        ]
        return sorted(buildings, key=lambda b: b.buildingId)

    async def save(self, building: BuildingResponse) -> BuildingResponse:
        """Create or overwrite a building record in RTDB."""
        await super().set(f"buildings/{building.buildingId}", {"name": building.name})
        return building

    async def delete(self, building_id: str) -> None:
        """Delete a building record from RTDB."""
        await super().delete(f"buildings/{building_id}")
