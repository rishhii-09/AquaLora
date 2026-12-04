"""Authentication dependencies for device-facing endpoints."""

import secrets

from fastapi import Depends, HTTPException, status
from fastapi.security import APIKeyHeader

from app.core.config import settings

_device_api_key_header = APIKeyHeader(name="X-API-Key", auto_error=False)


async def verify_device_api_key(
    api_key: str | None = Depends(_device_api_key_header),
) -> None:
    """Validate a device API key using a constant-time comparison."""
    configured_api_key = settings.device_api_key
    if configured_api_key is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Device API authentication is not configured",
        )
    expected_api_key = configured_api_key.get_secret_value()
    if api_key is None or not secrets.compare_digest(api_key, expected_api_key):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or missing device API key",
            headers={"WWW-Authenticate": "ApiKey"},
        )
