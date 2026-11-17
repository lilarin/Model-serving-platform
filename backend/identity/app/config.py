import socket
from functools import lru_cache
from pathlib import Path

from common.enums.streams import IDENTITY_EVENT_ACKS_STREAM, IDENTITY_EVENTS_STREAM
from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT_ENV_FILE = Path(__file__).resolve().parents[3] / ".env"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=ROOT_ENV_FILE,
        extra="ignore",
        populate_by_name=True,
    )
    database_url: str = Field(alias="PLATFORM_IDENTITY_DATABASE_URL", min_length=1)
    internal_secret: SecretStr = Field(alias="PLATFORM_IDENTITY_INTERNAL_SECRET")
    max_page_size: int = Field(default=100, gt=0)
    api_key_hash_secret: SecretStr = Field(
        alias="PLATFORM_IDENTITY_API_KEY_HASH_SECRET"
    )
    jwt_secret: SecretStr = Field(alias="PLATFORM_IDENTITY_JWT_SECRET")
    redis_url: str = Field(alias="PLATFORM_IDENTITY_REDIS_URL", min_length=1)
    jwt_access_token_minutes: int = Field(default=60, gt=0)
    event_stream: str = Field(default=IDENTITY_EVENTS_STREAM, min_length=1)
    outbox_batch_size: int = Field(default=100, gt=0)
    outbox_retry_interval_seconds: int = Field(default=5, gt=0)
    event_ack_stream: str = Field(default=IDENTITY_EVENT_ACKS_STREAM, min_length=1)
    event_ack_consumer_group: str = Field(default="identity", min_length=1)
    event_ack_consumer_name: str = Field(
        default_factory=socket.gethostname, min_length=1
    )
    event_ack_claim_idle_ms: int = Field(default=30000, gt=0)
    event_ack_block_ms: int = Field(default=1000, gt=0)
    host: str = Field(default="0.0.0.0", alias="PLATFORM_IDENTITY_HOST", min_length=1)
    port: int = Field(default=8000, alias="PLATFORM_IDENTITY_PORT", gt=0, le=65535)
    debug: bool = Field(default=False, alias="PLATFORM_IDENTITY_DEBUG")
    cors_origins: list[str] = Field(
        default_factory=list, alias="PLATFORM_IDENTITY_CORS_ORIGINS"
    )


@lru_cache
def get_settings() -> Settings:
    return Settings()  # pyright: ignore[reportCallIssue]
