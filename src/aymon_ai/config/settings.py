from functools import lru_cache
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Environment tabanlı, production ayarlarına genişlemeye hazır konfigürasyon."""

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_environment: Literal["development", "test", "staging", "production"] = "development"
    log_level: str = "INFO"
    server_host: str = "0.0.0.0"  # nosec B104
    server_port: int = Field(default=8000, ge=1, le=65_535)
    llm_mode: Literal["fake", "ollama"] = "fake"
    mcp_mode: Literal["fake", "streamable_http"] = "fake"
    ollama_base_url: str = "http://localhost:11434"
    ollama_model: str = "qwen3:8b"
    ollama_timeout_seconds: float = Field(default=120, ge=5, le=300)
    summary_mode: Literal["llm", "deterministic", "none"] = "llm"
    mcp_server_url: str | None = None
    mcp_bearer_token: str | None = Field(default=None, repr=False)
    auth_enabled: bool = False
    jwt_issuer: str = "aymon-backend"
    jwt_audience: str = "aymon-ai-gateway"
    max_alarm_limit: int = Field(default=100, ge=1, le=100)


@lru_cache
def get_settings() -> Settings:
    return Settings()
