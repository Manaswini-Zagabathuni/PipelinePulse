"""Centralized application configuration via pydantic-settings.

All settings are read from environment variables prefixed with
``PIPELINEPULSE_`` (optionally from a local ``.env`` file). Secrets must only
ever live in the environment or an untracked ``.env`` file.
"""

from __future__ import annotations

from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from the environment."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        env_prefix="PIPELINEPULSE_",
        extra="ignore",
    )

    app_name: str = "PipelinePulse"
    environment: str = "development"
    debug: bool = False

    database_url: str = Field(
        default="postgresql+psycopg://pipelinepulse:pipelinepulse@localhost:5432/pipelinepulse",
        description="SQLAlchemy database URL.",
    )

    log_level: str = "INFO"
    log_json: bool = False


@lru_cache
def get_settings() -> Settings:
    """Return a cached Settings instance."""
    return Settings()
