"""User profile schema corresponding to Firebase RTDB users/{uid}."""

from pydantic import BaseModel, Field

from app.schemas.common import UserRole


class UserProfile(BaseModel):
    """User record stored at users/{uid}."""

    uid: str
    name: str
    role: UserRole
    buildingId: str | None = None


class UserUpsertRequest(BaseModel):
    """Admin payload to create or update a user's RTDB profile and role."""

    name: str = Field(..., min_length=1, max_length=120)
    role: UserRole
    buildingId: str | None = Field(default=None, min_length=1, max_length=64)
