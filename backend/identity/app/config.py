from functools import lru_cache

from pydantic import Field, SecretStr

from app.database import DatabaseSettings


class Settings(DatabaseSettings):
    internal_secret: SecretStr = Field(alias="INTERNAL_AUTH_SECRET")
    max_page_size: int = Field(default=100, gt=0)
    api_key_hash_secret: SecretStr = Field(
        alias="IDENTITY_API_KEY_HASH_SECRET"
    )
    jwt_secret: SecretStr = Field(alias="IDENTITY_JWT_SECRET")
    jwt_access_token_minutes: int = Field(default=60, gt=0)
    host: str = Field(default="0.0.0.0", alias="IDENTITY_HOST", min_length=1)
    port: int = Field(default=8000, gt=0, le=65535)
    debug: bool = Field(default=True, alias="DEBUG")


@lru_cache
def get_settings() -> Settings:
    return Settings()  # pyright: ignore[reportCallIssue]
