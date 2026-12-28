"""Typed application settings loaded from environment variables and `.env`.

This module is the single source of configuration for the whole backend.
Every other module that needs a configurable value (API keys, timezone,
database location, ...) should go through `get_settings()` rather than
reading `os.environ` directly, so configuration stays centralized and typed.
"""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Typed application settings.

    Values are loaded from environment variables, falling back to a local
    ``.env`` file during development. See ``.env.example`` for the full list
    of required variables and example values.
    """

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # WhatsApp Cloud API
    whatsapp_cloud_api_token: str = Field(..., description="Meta WhatsApp Cloud API access token")
    whatsapp_phone_number_id: str = Field(..., description="Meta phone number ID the bot sends messages from")
    whatsapp_verify_token: str = Field(..., description="Token used to verify the webhook handshake with Meta")
    allowed_phone_number: str = Field(
        ..., description="The only phone number (E.164 format) allowed to interact with the bot"
    )
    whatsapp_dry_run: bool = Field(
        default=False,
        description=(
            "When true, outbound WhatsApp messages are logged to the console instead of sent via the "
            "real Cloud API - useful for local testing without working WhatsApp credentials"
        ),
    )

    # Market data providers
    finnhub_api_key: str = Field(..., description="API key for Finnhub")
    alphavantage_api_key: str = Field(..., description="API key for Alpha Vantage")

    # LLM
    anthropic_api_key: str = Field(..., description="API key for the Anthropic Claude API")
    anthropic_model: str = Field(
        default="claude-3-5-sonnet-latest", description="Claude model identifier used for briefs and Q&A"
    )

    # Database
    database_path: Path = Field(
        default=Path("db/stock_bot.sqlite3"), description="Filesystem path to the SQLite database file"
    )

    # Scheduling / timezone
    timezone: str = Field(
        default="Europe/Amsterdam",
        description="IANA timezone used for scheduling briefs and determining market hours",
    )

    # Logging
    log_level: str = Field(default="INFO", description="Python logging level (e.g. DEBUG, INFO, WARNING)")


@lru_cache
def get_settings() -> Settings:
    """Return a cached, process-wide `Settings` instance.

    Cached with `lru_cache` so settings are parsed from the environment once
    per process rather than on every call site.
    """
    return Settings()
