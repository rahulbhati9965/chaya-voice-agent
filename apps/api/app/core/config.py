from pathlib import Path
from functools import lru_cache
from pydantic_settings import BaseSettings, SettingsConfigDict


ROOT_ENV_FILE = Path(__file__).resolve().parents[4] / ".env"


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    app_name: str = "CHAYA Voice Agent API"
    app_env: str = "development"
    app_secret_key: str = "dev-secret-change-me-32-bytes-minimum-key"
    jwt_secret_key: str = "dev-jwt-secret-change-me-32-bytes-minimum"
    jwt_algorithm: str = "HS256"
    jwt_access_token_expire_minutes: int = 60

    database_url: str = "postgresql+psycopg://chaya:chaya@localhost:5432/chaya_voice_agent"

    voice_provider: str = "gemini"
    gemini_api_key: str = ""
    gemini_live_model: str = "gemini-4-live"

    openai_api_key: str = ""
    openai_realtime_model: str = "gpt-realtime-2.1-mini"

    cors_origins: str = "http://localhost:3000"
    default_timezone: str = "Asia/Kolkata"

    model_config = SettingsConfigDict(
        env_file=(".env", str(ROOT_ENV_FILE)),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @property
    def cors_origins_list(self) -> list[str]:
        """Return parsed list of allowed CORS origins."""
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]


@lru_cache
def get_settings() -> Settings:
    """Return cached application settings instance."""
    return Settings()
