from functools import lru_cache

from pydantic import Field, SecretStr

from app.database import DatabaseSettings


class Settings(DatabaseSettings):
    internal_secret: SecretStr = Field(alias="PLATFORM_IDENTITY_INTERNAL_SECRET")
    max_page_size: int = Field(default=100, gt=0)
    api_key_hash_secret: SecretStr = Field(
        alias="PLATFORM_IDENTITY_API_KEY_HASH_SECRET"
    )
    jwt_secret: SecretStr = Field(alias="PLATFORM_IDENTITY_JWT_SECRET")
    jwt_access_token_minutes: int = Field(default=60, gt=0)
    host: str = Field(default="0.0.0.0", alias="PLATFORM_IDENTITY_HOST", min_length=1)
    port: int = Field(default=8000, alias="PLATFORM_IDENTITY_PORT", gt=0, le=65535)
    debug: bool = Field(default=False, alias="PLATFORM_IDENTITY_DEBUG")
    cors_origins: list[str] = Field(
        default_factory=list, alias="PLATFORM_IDENTITY_CORS_ORIGINS"
    )


@lru_cache
def get_settings() -> Settings:
    return Settings()  # pyright: ignore[reportCallIssue]
