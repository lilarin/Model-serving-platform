from functools import lru_cache

from pydantic import Field, SecretStr

from app.database import DatabaseSettings


class Settings(DatabaseSettings):
    internal_secret: SecretStr = Field(alias="INTERNAL_AUTH_SECRET")
    identity_url: str = "http://identity:8000"
    catalog_url: str = "http://catalog:8000"
    identity_request_timeout_seconds: float = Field(default=30, gt=0)
    max_page_size: int = Field(default=100, gt=0)
    host: str = Field(min_length=1, alias="BILLING_HOST")
    port: int = Field(default=8000, gt=0, le=65535)
    debug: bool = Field(default=True, alias="DEBUG")
    trial_daily_request_limit: int = Field(default=300, gt=0)
    redis_url: str = Field(default="redis://redis:6379/0", alias="REDIS_URL")
    cache_ttl_seconds: int = Field(default=60, gt=0)


@lru_cache
def get_settings() -> Settings:
    return Settings()  # pyright: ignore[reportCallIssue]
