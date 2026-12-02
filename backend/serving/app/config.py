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

    identity_url: str = Field(alias="PLATFORM_SERVING_IDENTITY_URL")
    catalog_url: str = Field(alias="PLATFORM_SERVING_CATALOG_URL")
    billing_url: str = Field(alias="PLATFORM_SERVING_BILLING_URL")
    inference_url: str = Field(alias="PLATFORM_SERVING_INFERENCE_URL")
    identity_internal_secret: SecretStr = Field(
        alias="PLATFORM_IDENTITY_INTERNAL_SECRET"
    )
    catalog_internal_secret: SecretStr = Field(alias="PLATFORM_CATALOG_INTERNAL_SECRET")
    billing_internal_secret: SecretStr = Field(alias="PLATFORM_BILLING_INTERNAL_SECRET")
    inference_internal_secret: SecretStr = Field(
        alias="PLATFORM_INFERENCE_INTERNAL_AUTH_SECRET"
    )
    host: str = Field(default="0.0.0.0", alias="PLATFORM_SERVING_HOST")
    port: int = Field(default=8000, alias="PLATFORM_SERVING_PORT", gt=0, le=65535)
    debug: bool = Field(default=False, alias="PLATFORM_SERVING_DEBUG")
    request_timeout_seconds: float = Field(default=30, gt=0)


@lru_cache
def get_settings() -> Settings:
    return Settings()  # type: ignore[reportCallIssue]
