import socket
from functools import lru_cache

from common.enums.streams import (
    BILLING_OUTCOMES_STREAM,
    IDENTITY_EVENT_ACKS_STREAM,
    IDENTITY_EVENTS_STREAM,
    INFERENCE_TASKS_STREAM,
)
from pydantic import Field, SecretStr

from app.database import DatabaseSettings


class Settings(DatabaseSettings):
    internal_secret: SecretStr = Field(alias="PLATFORM_BILLING_INTERNAL_SECRET")
    identity_url: str = Field(min_length=1, alias="PLATFORM_BILLING_IDENTITY_URL")
    catalog_url: str = Field(
        default="http://catalog:8000",
        min_length=1,
        alias="PLATFORM_BILLING_CATALOG_URL",
    )
    identity_request_timeout_seconds: float = Field(default=30, gt=0)
    redis_url: str = Field(min_length=1, alias="PLATFORM_BILLING_REDIS_URL")
    identity_event_stream: str = Field(default=IDENTITY_EVENTS_STREAM, min_length=1)
    identity_event_ack_stream: str = Field(
        default=IDENTITY_EVENT_ACKS_STREAM, min_length=1
    )
    inference_event_stream: str = Field(default=INFERENCE_TASKS_STREAM, min_length=1)
    event_consumer_group: str = Field(default="billing", min_length=1)
    event_consumer_name: str = Field(default_factory=socket.gethostname, min_length=1)
    event_block_ms: int = Field(default=1000, gt=0)
    event_claim_idle_ms: int = Field(default=30000, gt=0)
    event_batch_size: int = Field(default=100, gt=0)
    max_page_size: int = Field(default=100, gt=0)
    host: str = Field(min_length=1, alias="PLATFORM_BILLING_HOST")
    port: int = Field(gt=0, le=65535, alias="PLATFORM_BILLING_PORT")
    debug: bool = Field(default=False, alias="PLATFORM_BILLING_DEBUG")
    cors_origins: list[str] = Field(
        default_factory=list, alias="PLATFORM_BILLING_CORS_ORIGINS"
    )
    trial_daily_request_limit: int = Field(default=300, gt=0)


class OutcomePublisherSettings(DatabaseSettings):
    redis_url: str = Field(min_length=1, alias="PLATFORM_BILLING_REDIS_URL")
    billing_outcomes_stream: str = Field(default=BILLING_OUTCOMES_STREAM, min_length=1)
    outcome_publish_lease_seconds: int = Field(default=30, gt=0)
    outcome_publish_retry_seconds: int = Field(default=5, gt=0)
    outcome_publish_batch_size: int = Field(default=100, gt=0)
    outcome_publish_poll_seconds: float = Field(default=1, gt=0)


@lru_cache
def get_settings() -> Settings:
    return Settings()  # pyright: ignore[reportCallIssue]


@lru_cache
def get_outcome_publisher_settings() -> OutcomePublisherSettings:
    return OutcomePublisherSettings()  # pyright: ignore[reportCallIssue]
