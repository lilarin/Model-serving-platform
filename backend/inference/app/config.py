from functools import lru_cache
from pathlib import Path

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=Path(__file__).resolve().parents[3] / ".env",
        extra="ignore",
        populate_by_name=True,
    )

    billing_url: str = "http://billing:8000"
    catalog_url: str = "http://catalog:8000"
    runtime_url: str = "http://catalog:8000"
    identity_url: str = "http://identity:8000"
    rabbitmq_url: SecretStr = Field(..., alias="PLATFORM_RABBITMQ_URL")
    inference_timeout_seconds: float = Field(default=300, gt=0)
    inference_retry_delay_seconds: int = Field(default=5, gt=0)
    inference_max_attempts: int = Field(default=3, ge=1)
    internal_auth_secret: SecretStr = Field(
        ..., alias="PLATFORM_INFERENCE_INTERNAL_AUTH_SECRET"
    )
    host: str = Field(..., alias="PLATFORM_INFERENCE_HOST")
    port: int = Field(..., alias="PLATFORM_INFERENCE_PORT", gt=0, le=65535)
    debug: bool = Field(default=False, alias="PLATFORM_INFERENCE_DEBUG")
    cors_origins: list[str] = Field(
        default_factory=list, alias="PLATFORM_INFERENCE_CORS_ORIGINS"
    )
    request_timeout_seconds: float = Field(default=30, gt=0)


@lru_cache
def get_settings() -> Settings:
    return Settings()  # type: ignore[reportCallIssue]
