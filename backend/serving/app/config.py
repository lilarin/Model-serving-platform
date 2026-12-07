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

    identity_url: str = "http://identity:8000"
    catalog_url: str = "http://catalog:8000"
    billing_url: str = "http://billing:8000"
    internal_auth_secret: SecretStr = Field(alias="INTERNAL_AUTH_SECRET")
    rabbitmq_url: SecretStr = Field(alias="RABBITMQ_URL")
    redis_url: str = Field(default="redis://redis:6379/0", alias="REDIS_URL")
    inference_timeout_seconds: float = Field(default=300, gt=0)
    workspace_api_rate_per_minute: int = Field(
        default=30, gt=0, alias="WORKSPACE_API_RATE_PER_MINUTE"
    )
    workspace_api_burst: int = Field(default=5, gt=0, alias="WORKSPACE_API_BURST")
    host: str = Field(default="0.0.0.0", alias="SERVING_HOST")
    port: int = Field(default=8000, gt=0, le=65535)
    debug: bool = Field(default=True, alias="DEBUG")
    request_timeout_seconds: float = Field(default=30, gt=0)


@lru_cache
def get_settings() -> Settings:
    return Settings()  # type: ignore[reportCallIssue]
