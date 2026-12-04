"""Shared async Firebase RTDB access helpers."""

import asyncio
from typing import Any

from firebase_admin import db
from firebase_admin.exceptions import FirebaseError

from app.core.config import Settings
from app.core.exceptions import ExternalServiceError
from app.core.firebase import get_rtdb_reference
from app.core.logging import get_logger

logger = get_logger(__name__)


class FirebaseRTDBRepository:
    """Base helper providing non-blocking async wrappers around Firebase RTDB calls."""

    def __init__(self, settings: Settings) -> None:
        self._settings = settings

    def _ref(self, path: str) -> db.Reference:
        return get_rtdb_reference(self._settings, path)

    async def get(self, path: str) -> Any:
        """Read a JSON value from the given RTDB path."""
        try:
            return await asyncio.to_thread(lambda: self._ref(path).get())
        except FirebaseError as exc:
            logger.error("Firebase RTDB GET failed at '%s': %s", path, exc)
            raise ExternalServiceError("Failed to read data from Firebase RTDB.") from exc

    async def set(self, path: str, value: Any) -> None:
        """Overwrite the JSON value at the given RTDB path."""
        try:
            await asyncio.to_thread(lambda: self._ref(path).set(value))
        except FirebaseError as exc:
            logger.error("Firebase RTDB SET failed at '%s': %s", path, exc)
            raise ExternalServiceError("Failed to write data to Firebase RTDB.") from exc

    async def update(self, path: str, values: dict[str, Any]) -> None:
        """Patch multiple child keys at the given RTDB path."""
        try:
            await asyncio.to_thread(lambda: self._ref(path).update(values))
        except FirebaseError as exc:
            logger.error("Firebase RTDB UPDATE failed at '%s': %s", path, exc)
            raise ExternalServiceError("Failed to update data in Firebase RTDB.") from exc

    async def push(self, path: str, value: dict[str, Any]) -> str:
        """Push a new child with an auto-generated Firebase key and return the key."""
        try:
            ref = await asyncio.to_thread(lambda: self._ref(path).push(value))
            return str(ref.key)
        except FirebaseError as exc:
            logger.error("Firebase RTDB PUSH failed at '%s': %s", path, exc)
            raise ExternalServiceError("Failed to push record to Firebase RTDB.") from exc

    async def delete(self, path: str) -> None:
        """Delete the node at the given RTDB path."""
        try:
            await asyncio.to_thread(lambda: self._ref(path).delete())
        except FirebaseError as exc:
            logger.error("Firebase RTDB DELETE failed at '%s': %s", path, exc)
            raise ExternalServiceError("Failed to delete data from Firebase RTDB.") from exc

    async def get_ordered_last(self, path: str, limit: int) -> dict[str, Any]:
        """Query the last N children ordered by key from an RTDB path."""
        try:
            result = await asyncio.to_thread(
                lambda: self._ref(path).order_by_key().limit_to_last(limit).get()
            )
            return dict(result) if isinstance(result, dict) else {}
        except FirebaseError as exc:
            logger.error("Firebase RTDB QUERY failed at '%s': %s", path, exc)
            raise ExternalServiceError("Failed to query data from Firebase RTDB.") from exc
