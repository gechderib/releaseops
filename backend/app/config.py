from functools import lru_cache
from typing import Any

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class ConfigError(RuntimeError):
    """Raised at startup when real-mode integrations are selected without credentials."""


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # --- Database ---
    database_url: str = "postgresql+psycopg://releasops:releasops@localhost:5432/releasops"

    # --- Auth ---
    jwt_secret: str = "change-me-dev-secret"
    jwt_algorithm: str = "HS256"
    jwt_expire_minutes: int = 120

    # --- Mock switches ---
    mock_integrations: bool = True
    mock_github: bool | None = None
    mock_llm: bool | None = None
    mock_telegram: bool | None = None

    @field_validator("mock_github", "mock_llm", "mock_telegram", mode="before")
    @classmethod
    def _blank_env_means_unset(cls, value: Any) -> Any:
        """`docker compose`'s `env_file:` sets a bare `KEY=` line to an empty
        string, not an unset variable -- treat that the same as "not set" so
        these per-service overrides fall through to MOCK_INTEGRATIONS, per
        the .env.example comment, instead of failing bool parsing."""
        if isinstance(value, str) and value.strip() == "":
            return None
        return value

    # --- GitHub ---
    github_token: str = ""
    github_webhook_secret: str = "dev-webhook-secret"
    github_api_base_url: str = "https://api.github.com"

    # --- Gemini ---
    gemini_api_key: str = ""
    gemini_model: str = "gemini-2.0-flash"
    embedding_model: str = "text-embedding-004"
    embedding_dim: int = 768

    # --- Telegram ---
    telegram_bot_token: str = ""
    telegram_chat_id: str = ""

    # --- Backend ---
    cors_origins: str = "http://localhost:5173"
    log_level: str = "INFO"

    def use_mock_github(self) -> bool:
        return self.mock_github if self.mock_github is not None else self.mock_integrations

    def use_mock_llm(self) -> bool:
        return self.mock_llm if self.mock_llm is not None else self.mock_integrations

    def use_mock_telegram(self) -> bool:
        return self.mock_telegram if self.mock_telegram is not None else self.mock_integrations

    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    def validate_integration_credentials(self) -> None:
        """Fail fast at startup if real mode is selected without matching credentials."""
        if not self.use_mock_github() and not self.github_token:
            raise ConfigError("MOCK_GITHUB=false requires GITHUB_TOKEN to be set")
        if not self.use_mock_llm() and not self.gemini_api_key:
            raise ConfigError("MOCK_LLM=false requires GEMINI_API_KEY to be set")
        if not self.use_mock_telegram() and not self.telegram_bot_token:
            raise ConfigError("MOCK_TELEGRAM=false requires TELEGRAM_BOT_TOKEN to be set")


@lru_cache
def get_settings() -> Settings:
    return Settings()
