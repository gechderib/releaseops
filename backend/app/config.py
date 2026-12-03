from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class ConfigError(RuntimeError):
    """Raised at startup when a required integration credential is missing."""


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # --- Database ---
    database_url: str = "postgresql+psycopg://releasops:releasops@localhost:5432/releasops"

    # --- Auth ---
    jwt_secret: str = "change-me-dev-secret"
    jwt_algorithm: str = "HS256"
    jwt_expire_minutes: int = 120

    # --- GitHub ---
    github_token: str = ""
    github_webhook_secret: str = "dev-webhook-secret"
    github_api_base_url: str = "https://api.github.com"

    # --- Gemini ---
    gemini_api_key: str = ""
    gemini_model: str = "gemini-3.5-flash-lite"
    embedding_model: str = "gemini-embedding-001"
    embedding_dim: int = 768

    # --- Telegram ---
    telegram_bot_token: str = ""
    telegram_chat_id: str = ""

    # --- Backend ---
    cors_origins: str = "http://localhost:5173"
    log_level: str = "INFO"

    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    def validate_integration_credentials(self) -> None:
        """Fail fast at startup rather than with a confusing error on first use."""
        if not self.github_token:
            raise ConfigError("GITHUB_TOKEN must be set")
        if not self.gemini_api_key:
            raise ConfigError("GEMINI_API_KEY must be set")
        if not self.telegram_bot_token:
            raise ConfigError("TELEGRAM_BOT_TOKEN must be set")


@lru_cache
def get_settings() -> Settings:
    return Settings()
