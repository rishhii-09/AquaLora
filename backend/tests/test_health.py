"""Tests for the health endpoint."""

from fastapi.testclient import TestClient

from app.core.config import settings
from app.main import app


def test_health_returns_status_and_environment() -> None:
    """The health endpoint exposes service status and configured environment."""
    response = TestClient(app).get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok", "environment": settings.environment}
