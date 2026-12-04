"""Authentication and authorization utilities for devices and admin users."""

import hmac
from collections.abc import Callable
from typing import Annotated, Any

from fastapi import Depends, Header
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel

from app.core.config import Settings, get_settings
from app.core.exceptions import AuthenticationError, ConfigurationError
from app.core.firebase import verify_id_token

bearer_scheme = HTTPBearer(auto_error=False)

TokenVerifier = Callable[[str], dict[str, Any]]


class AuthenticatedUser(BaseModel):
    """Represents an authenticated Firebase user with role metadata."""

    uid: str
    email: str | None = None
    name: str | None = None
    role: str
    buildingId: str | None = None


def verify_device_api_key(
    settings: Annotated[Settings, Depends(get_settings)],
    x_api_key: Annotated[str | None, Header(alias="X-API-Key")] = None,
) -> str:
    """Validate the gateway X-API-Key header using constant-time comparison."""
    configured_keys = settings.device_api_keys_list
    if not configured_keys:
        raise ConfigurationError("DEVICE_API_KEYS is not configured on the server.")

    if not x_api_key:
        raise AuthenticationError("Missing X-API-Key header.")

    for valid_key in configured_keys:
        if hmac.compare_digest(x_api_key, valid_key):
            return x_api_key

    raise AuthenticationError("Invalid X-API-Key header.")


def extract_bearer_token(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer_scheme)],
) -> str:
    """Extract a Bearer token from the Authorization header."""
    if credentials is None or credentials.scheme.lower() != "bearer" or not credentials.credentials:
        raise AuthenticationError("Missing or invalid Authorization Bearer token.")
    return credentials.credentials


def get_token_verifier(
    settings: Annotated[Settings, Depends(get_settings)],
) -> TokenVerifier:
    """Return a callable that verifies Firebase ID tokens using current settings."""

    def _verify(token: str) -> dict[str, Any]:
        return verify_id_token(settings, token)

    return _verify
