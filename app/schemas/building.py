"""Building schemas corresponding to Firebase RTDB buildings/{buildingId}."""

from pydantic import BaseModel, Field


class BuildingCreate(BaseModel):
    """Payload to create or register a residential building."""

    buildingId: str = Field(
        ...,
        min_length=1,
        max_length=64,
        pattern=r"^[a-zA-Z0-9_-]+$",
        description="Unique building identifier used as RTDB key.",
    )
    name: str = Field(..., min_length=1, max_length=120)


class BuildingUpdate(BaseModel):
    """Payload to update a building's metadata."""

    name: str = Field(..., min_length=1, max_length=120)


class BuildingResponse(BaseModel):
    """Representation of a building stored in RTDB."""

    buildingId: str
    name: str
