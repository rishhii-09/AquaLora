"""Custom domain exceptions and consistent JSON error response handlers."""

from collections.abc import Sequence
from typing import Any

from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.core.logging import get_logger

logger = get_logger(__name__)


class AquaLoraError(Exception):
    """Base application exception rendered as a structured JSON error."""

    status_code: int = status.HTTP_500_INTERNAL_SERVER_ERROR
    code: str = "internal_error"

    def __init__(
        self,
        message: str,
        *,
        code: str | None = None,
        status_code: int | None = None,
        details: dict[str, Any] | Sequence[Any] | None = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        if code is not None:
            self.code = code
        if status_code is not None:
            self.status_code = status_code
        self.details = details


class NotFoundError(AquaLoraError):
    """Raised when a requested entity does not exist."""

    status_code = status.HTTP_404_NOT_FOUND
    code = "not_found"


class ConflictError(AquaLoraError):
    """Raised when creating or modifying a resource violates uniqueness or state rules."""

    status_code = status.HTTP_409_CONFLICT
    code = "conflict"


class DomainValidationError(AquaLoraError):
    """Raised when domain invariants or business inputs fail validation."""

    status_code = status.HTTP_422_UNPROCESSABLE_CONTENT
    code = "validation_error"


class AuthenticationError(AquaLoraError):
    """Raised when credentials or API keys are missing or invalid."""

    status_code = status.HTTP_401_UNAUTHORIZED
    code = "unauthorized"


class AuthorizationError(AquaLoraError):
    """Raised when an authenticated principal lacks required permissions."""

    status_code = status.HTTP_403_FORBIDDEN
    code = "forbidden"


class ExternalServiceError(AquaLoraError):
    """Raised when an upstream service such as Firebase fails or is unreachable."""

    status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    code = "external_service_error"


class ConfigurationError(AquaLoraError):
    """Raised when required environment configuration is missing or invalid."""

    status_code = status.HTTP_500_INTERNAL_SERVER_ERROR
    code = "configuration_error"


def build_error_payload(
    *,
    code: str,
    message: str,
    details: dict[str, Any] | Sequence[Any] | None = None,
) -> dict[str, Any]:
    """Build a uniform JSON error envelope."""
    return {
        "error": {
            "code": code,
            "message": message,
            "details": details,
        }
    }


def register_exception_handlers(app: FastAPI) -> None:
    """Register global exception handlers on the FastAPI application."""

    @app.exception_handler(AquaLoraError)
    async def handle_aqualora_error(request: Request, exc: AquaLoraError) -> JSONResponse:
        logger.warning(
            "Domain error on %s %s: code=%s status=%s message=%s",
            request.method,
            request.url.path,
            exc.code,
            exc.status_code,
            exc.message,
        )
        return JSONResponse(
            status_code=exc.status_code,
            content=build_error_payload(
                code=exc.code,
                message=exc.message,
                details=exc.details,
            ),
        )

    @app.exception_handler(RequestValidationError)
    async def handle_validation_error(
        request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        logger.warning(
            "Request validation failed on %s %s: %s",
            request.method,
            request.url.path,
            exc.errors(),
        )
        return JSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            content=build_error_payload(
                code="request_validation_error",
                message="Request payload or parameters failed validation.",
                details=exc.errors(),
            ),
        )

    @app.exception_handler(StarletteHTTPException)
    async def handle_http_exception(
        request: Request, exc: StarletteHTTPException
    ) -> JSONResponse:
        logger.warning(
            "HTTP exception on %s %s: status=%s detail=%s",
            request.method,
            request.url.path,
            exc.status_code,
            exc.detail,
        )
        return JSONResponse(
            status_code=exc.status_code,
            content=build_error_payload(
                code="http_error",
                message=str(exc.detail),
            ),
        )

    @app.exception_handler(Exception)
    async def handle_unexpected_error(request: Request, exc: Exception) -> JSONResponse:
        logger.exception("Unhandled exception on %s %s", request.method, request.url.path)
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content=build_error_payload(
                code="internal_server_error",
                message="An unexpected internal error occurred.",
            ),
        )
