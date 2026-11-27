import socket
from functools import lru_cache
from pathlib import Path
from typing import Self

from common.enums.streams import (
    BILLING_OUTCOME_ACK_STREAM,
    BILLING_OUTCOMES_STREAM,
    INFERENCE_TASKS_STREAM,
)
from pydantic import Field, SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=Path(__file__).resolve().parents[3] / ".env",
        extra="ignore",
        populate_by_name=True,
    )

    database_url: str = Field(..., alias="PLATFORM_INFERENCE_DATABASE_URL")
    billing_url: str = Field(..., alias="PLATFORM_INFERENCE_BILLING_URL")
    catalog_url: str = Field(..., alias="PLATFORM_INFERENCE_CATALOG_URL")
    runtime_url: str = Field(..., alias="PLATFORM_INFERENCE_RUNTIME_URL")
    identity_url: str = Field(..., alias="PLATFORM_INFERENCE_IDENTITY_URL")
    redis_url: str = Field(..., alias="PLATFORM_INFERENCE_REDIS_URL")
    event_stream: str = Field(default=INFERENCE_TASKS_STREAM, min_length=1)
    billing_outcomes_stream: str = Field(default=BILLING_OUTCOMES_STREAM, min_length=1)
    billing_outcome_ack_stream: str = Field(
        default=BILLING_OUTCOME_ACK_STREAM, min_length=1
    )
    usage_outcome_consumer_group: str = Field(default="inference-usage", min_length=1)
    usage_outcome_batch_size: int = Field(default=100, gt=0)
    usage_outcome_block_ms: int = Field(default=5000, gt=0)
    usage_outcome_claim_idle_ms: int = Field(default=60000, gt=0)
    stream_heartbeat_seconds: float = Field(default=15, gt=0)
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
    worker_job_timeout_seconds: int = Field(
        ..., alias="PLATFORM_INFERENCE_WORKER_JOB_TIMEOUT_SECONDS", gt=0
    )
    max_page_size: int = Field(default=100, gt=0)
    outbox_lease_seconds: int = Field(default=60, gt=0)
    outbox_retry_seconds: int = Field(default=5, gt=0)
    terminal_outbox_replay_interval_seconds: int = Field(default=60, gt=0)
    max_attempts: int = Field(default=3, gt=0)
    worker_id: str = Field(default_factory=socket.gethostname, min_length=1)

    @model_validator(mode="after")
    def validate_outbox_lease(self) -> Self:
        if self.outbox_lease_seconds <= self.request_timeout_seconds:
            raise ValueError("outbox lease must exceed the service request timeout")
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()  # type: ignore[reportCallIssue]
