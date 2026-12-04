"""Application configuration loaded from environment variables."""

from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Runtime configuration for the AquaLora FastAPI backend."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    app_name: str = Field(default="AquaLora Backend")
    app_env: str = Field(default="development")
    app_debug: bool = Field(default=False)
    log_level: str = Field(default="INFO")
    api_v1_prefix: str = Field(default="/api/v1")

    cors_origins: str = Field(default="http://localhost:3000")
    device_api_keys: str = Field(default="")

    firebase_database_url: str = Field(default="")
    firebase_credentials_path: str | None = Field(default=None)
    firebase_credentials_json: str | None = Field(default=None)

    @property
    def cors_origins_list(self) -> list[str]:
        """Parse comma-separated CORS origins into a clean list."""
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def device_api_keys_list(self) -> list[str]:
        """Parse comma-separated gateway API keys into a clean list."""
        return [key.strip() for key in self.device_api_keys.split(",") if key.strip()]


@lru_cache
def get_settings() -> Settings:
    """Return cached application settings loaded from the environment."""
    return Settings()
