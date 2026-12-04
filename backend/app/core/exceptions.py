"""Application exceptions and consistent JSON error handlers."""

from fastapi import FastAPI, Request
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException


class AppException(Exception):
    """Base class for expected application errors."""

    code = "application_error"
    status_code = 500

    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message


class TankNotFound(AppException):
    """Raised when a requested tank does not exist."""

    code = "tank_not_found"
    status_code = 404

    def __init__(self, message: str = "Tank not found") -> None:
        super().__init__(message)


class InvalidReading(AppException):
    """Raised when a sensor reading is invalid."""

    code = "invalid_reading"
    status_code = 422

    def __init__(self, message: str = "Invalid sensor reading") -> None:
        super().__init__(message)


class FirebaseConfigurationError(AppException):
    """Raised when Firebase access is requested without required settings."""

    code = "firebase_not_configured"
    status_code = 503

    def __init__(self, message: str = "Firebase is not configured") -> None:
        super().__init__(message)


def register_exception_handlers(application: FastAPI) -> None:
    """Register consistent JSON handlers for expected API errors."""

    @application.exception_handler(AppException)
    async def handle_app_exception(
        _request: Request, exc: AppException
    ) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content={"error": {"code": exc.code, "message": exc.message}},
        )

    @application.exception_handler(StarletteHTTPException)
    async def handle_http_exception(
        _request: Request, exc: StarletteHTTPException
    ) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content={
                "error": {
                    "code": "http_error",
                    "message": jsonable_encoder(exc.detail),
                }
            },
            headers=exc.headers,
        )

    @application.exception_handler(RequestValidationError)
    async def handle_validation_exception(
        _request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        return JSONResponse(
            status_code=422,
            content={
                "error": {
                    "code": "validation_error",
                    "message": "Request validation failed",
                    "details": jsonable_encoder(exc.errors()),
                }
            },
        )
