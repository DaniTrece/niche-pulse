"""Application settings loaded from environment variables."""

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Runtime configuration backed by environment variables and `.env` files.

    Attributes:
        database_url: SQLAlchemy connection string (SQLite by default, PostgreSQL-ready).
        sql_echo: Whether to echo generated SQL statements to stdout.
        default_currency: Default ISO 4217 currency code for profit calculations.
        log_level: Root Python logging level name.
        telegram_bot_token: Optional Telegram Bot API token for alerts.
        telegram_chat_id: Optional destination chat ID for Telegram alerts.
    """

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    database_url: str = Field(default="sqlite:///./niche_pulse.db")
    sql_echo: bool = Field(default=False)
    default_currency: str = Field(default="EUR", min_length=3, max_length=3)
    log_level: str = Field(default="INFO")
    telegram_bot_token: str | None = Field(default=None)
    telegram_chat_id: str | None = Field(default=None)


def get_settings() -> Settings:
    """Build a fresh Settings instance from the current environment."""
    return Settings()
