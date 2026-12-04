"""Firebase RTDB repository for users/{uid}."""

from app.repositories.base import FirebaseRTDBRepository
from app.schemas.common import UserRole
from app.schemas.user import UserProfile


class FirebaseUserRepository(FirebaseRTDBRepository):
    """Persists user profiles and roles in Firebase RTDB under users/{uid}."""

    async def get(self, uid: str) -> UserProfile | None:
        """Fetch a user profile by Firebase UID."""
        data = await super().get(f"users/{uid}")
        if not isinstance(data, dict):
            return None
        return UserProfile(
            uid=uid,
            name=str(data.get("name", "")),
            role=UserRole(str(data["role"])),
            buildingId=str(data["buildingId"]) if data.get("buildingId") else None,
        )

    async def list_all(self) -> list[UserProfile]:
        """List all user profiles stored in RTDB."""
        raw = await super().get("users")
        if not isinstance(raw, dict):
            return []
        users = [
            UserProfile(
                uid=str(uid),
                name=str(payload.get("name", "")),
                role=UserRole(str(payload["role"])),
                buildingId=str(payload["buildingId"]) if payload.get("buildingId") else None,
            )
            for uid, payload in raw.items()
            if isinstance(payload, dict) and "role" in payload
        ]
        return sorted(users, key=lambda u: u.uid)

    async def save(self, user: UserProfile) -> UserProfile:
        """Create or update a user profile at users/{uid}."""
        await super().set(
            f"users/{user.uid}",
            {
                "name": user.name,
                "role": user.role.value,
                "buildingId": user.buildingId,
            },
        )
        return user
