"""User profile management service for admin operations."""

from app.core.exceptions import NotFoundError
from app.core.logging import get_logger
from app.repositories.interfaces import BuildingRepositoryProtocol, UserRepositoryProtocol
from app.schemas.user import UserProfile, UserUpsertRequest

logger = get_logger(__name__)


class UserService:
    """Manages user roles and building assignments in Firebase RTDB."""

    def __init__(
        self,
        user_repo: UserRepositoryProtocol,
        building_repo: BuildingRepositoryProtocol,
    ) -> None:
        self._user_repo = user_repo
        self._building_repo = building_repo

    async def list_users(self) -> list[UserProfile]:
        """Return all user profiles."""
        return await self._user_repo.list_all()

    async def get_user(self, uid: str) -> UserProfile:
        """Return a user profile by UID or raise NotFoundError."""
        user = await self._user_repo.get(uid)
        if user is None:
            raise NotFoundError(f"User '{uid}' was not found.")
        return user

    async def upsert_user(self, uid: str, payload: UserUpsertRequest) -> UserProfile:
        """Create or update a user's profile and role in RTDB."""
        if payload.buildingId is not None:
            building = await self._building_repo.get(payload.buildingId)
            if building is None:
                raise NotFoundError(f"Building '{payload.buildingId}' was not found.")

        profile = UserProfile(
            uid=uid,
            name=payload.name,
            role=payload.role,
            buildingId=payload.buildingId,
        )
        saved = await self._user_repo.save(profile)
        logger.info("Upserted user '%s' with role='%s'", uid, saved.role.value)
        return saved
