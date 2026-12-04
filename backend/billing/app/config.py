from functools import lru_cache

from pydantic import Field, SecretStr

from app.database import DatabaseSettings


class Settings(DatabaseSettings):
    internal_secret: SecretStr = Field(alias="PLATFORM_BILLING_INTERNAL_SECRET")
    identity_url: str = "http://identity:8000"
    catalog_url: str = "http://catalog:8000"
    identity_request_timeout_seconds: float = Field(default=30, gt=0)
    max_page_size: int = Field(default=100, gt=0)
    host: str = Field(min_length=1, alias="PLATFORM_BILLING_HOST")
    port: int = Field(gt=0, le=65535, alias="PLATFORM_BILLING_PORT")
    debug: bool = Field(default=False, alias="PLATFORM_BILLING_DEBUG")
    cors_origins: list[str] = Field(
        default_factory=list, alias="PLATFORM_BILLING_CORS_ORIGINS"
    )
    trial_daily_request_limit: int = Field(default=300, gt=0)


@lru_cache
def get_settings() -> Settings:
    return Settings()  # pyright: ignore[reportCallIssue]
