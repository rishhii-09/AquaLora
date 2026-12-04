"""Firebase Admin SDK initialization and Realtime Database / Auth helpers."""

import json
from pathlib import Path
from typing import Any

import firebase_admin
from firebase_admin import auth, credentials, db

from app.core.config import Settings
from app.core.exceptions import AuthenticationError, ConfigurationError, ExternalServiceError
from app.core.logging import get_logger

logger = get_logger(__name__)


def _load_credential(settings: Settings) -> credentials.Base:
    """Load Firebase service account credentials from JSON string or file path."""
    if settings.firebase_credentials_json:
        try:
            cred_dict = json.loads(settings.firebase_credentials_json)
        except json.JSONDecodeError as exc:
            raise ConfigurationError(
                "FIREBASE_CREDENTIALS_JSON is not valid JSON."
            ) from exc
        return credentials.Certificate(cred_dict)

    if settings.firebase_credentials_path:
        cred_path = Path(settings.firebase_credentials_path)
        if not cred_path.is_file():
            raise ConfigurationError(
                f"Firebase credentials file not found at '{cred_path}'."
            )
        return credentials.Certificate(str(cred_path))

    raise ConfigurationError(
        "Firebase credentials are not configured. Set FIREBASE_CREDENTIALS_PATH "
        "or FIREBASE_CREDENTIALS_JSON."
    )


def ensure_firebase_initialized(settings: Settings) -> firebase_admin.App:
    """Initialize and return the default Firebase Admin app if not already initialized."""
    try:
        return firebase_admin.get_app()
    except ValueError:
        pass

    if not settings.firebase_database_url:
        raise ConfigurationError("FIREBASE_DATABASE_URL is not configured.")

    cred = _load_credential(settings)
    app = firebase_admin.initialize_app(
        cred,
        options={"databaseURL": settings.firebase_database_url},
    )
    logger.info("Initialized Firebase Admin SDK for RTDB %s", settings.firebase_database_url)
    return app


def get_rtdb_reference(settings: Settings, path: str = "/") -> db.Reference:
    """Return a Firebase RTDB Reference rooted at the given path."""
    app = ensure_firebase_initialized(settings)
    try:
        return db.reference(path, app=app)
    except Exception as exc:  # pragma: no cover - defensive SDK wrapper
        raise ExternalServiceError("Failed to obtain Firebase RTDB reference.") from exc


def verify_id_token(settings: Settings, id_token: str) -> dict[str, Any]:
    """Verify a Firebase ID token and return decoded claims."""
    app = ensure_firebase_initialized(settings)
    try:
        decoded: dict[str, Any] = auth.verify_id_token(id_token, app=app)
        return decoded
    except Exception as exc:
        logger.warning("Firebase ID token verification failed: %s", exc)
        raise AuthenticationError("Invalid or expired Firebase ID token.") from exc
