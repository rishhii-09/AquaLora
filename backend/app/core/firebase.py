"""Firebase Admin SDK initialization and Realtime Database access."""

from threading import Lock

import firebase_admin
from firebase_admin import credentials, db

from app.core.config import settings
from app.core.exceptions import FirebaseConfigurationError

_initialization_lock = Lock()


def _get_firebase_app() -> firebase_admin.App:
    """Return the initialized Firebase app, creating it once when needed."""
    if settings.firebase_credentials_path is None:
        raise FirebaseConfigurationError(
            "FIREBASE_CREDENTIALS_PATH is not configured"
        )
    if settings.firebase_database_url is None:
        raise FirebaseConfigurationError("FIREBASE_DATABASE_URL is not configured")

    with _initialization_lock:
        try:
            return firebase_admin.get_app()
        except ValueError:
            certificate = credentials.Certificate(
                str(settings.firebase_credentials_path)
            )
            return firebase_admin.initialize_app(
                certificate,
                {"databaseURL": str(settings.firebase_database_url)},
            )


def get_db_reference(path: str | None = None) -> db.Reference:
    """Return a Firebase Realtime Database reference at the requested path."""
    return db.reference(path, app=_get_firebase_app())
