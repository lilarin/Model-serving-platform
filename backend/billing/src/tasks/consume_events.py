import logging
from contextlib import AsyncExitStack
from datetime import UTC, datetime
from typing import Annotated, cast
from uuid import uuid5

from common.enums.streams import BILLING_OUTCOME_ACK_STREAM
from common.schemas.identity import TenantRegistered, TenantRegistrationAcknowledged
from common.schemas.tasks import (
    BillingOutcomeAcknowledged,
    InferenceTaskFailed,
    InferenceTaskSucceeded,
)
from pydantic import Field, TypeAdapter
from redis.asyncio import Redis
from redis.exceptions import ResponseError

from src.repositories.billing_unit_of_work import PostgresBillingUnitOfWork
from src.services.billing import BillingService

BillingEvent = Annotated[
    TenantRegistered
    | InferenceTaskSucceeded
    | InferenceTaskFailed
    | BillingOutcomeAcknowledged,
    Field(discriminator="event_type"),
]
event_adapter = TypeAdapter(BillingEvent)
logger = logging.getLogger(__name__)


def event_streams(
    identity_event_stream: str, inference_event_stream: str
) -> tuple[str, str, str]:
    return (
        identity_event_stream,
        inference_event_stream,
        BILLING_OUTCOME_ACK_STREAM,
    )


async def ensure_consumer_group(
    redis: Redis,
    identity_event_stream: str,
    inference_event_stream: str,
    consumer_group: str,
) -> None:
    for stream in event_streams(identity_event_stream, inference_event_stream):
        try:
            await redis.xgroup_create(
                stream,
                consumer_group,
                id="0-0",
                mkstream=True,
            )
        except ResponseError as error:
            if "BUSYGROUP" not in str(error):
                raise


async def consume_message(
    redis: Redis,
    unit_of_work: PostgresBillingUnitOfWork,
    consumer_group: str,
    trial_daily_request_limit: int,
    identity_event_ack_stream: str,
    stream: str,
    message_id: str,
    fields: dict[str, str],
) -> None:
    try:
        event = event_adapter.validate_json(fields["payload"])
        await BillingService(
            unit_of_work,
            trial_daily_request_limit,
        ).handle_event(event)
        if isinstance(event, TenantRegistered):
            acknowledgement = TenantRegistrationAcknowledged(
                schema_version="v1",
                event_type="billing.tenant_registration_acknowledged.v1",
                event_id=uuid5(
                    event.event_id,
                    "billing.tenant_registration_acknowledged.v1",
                ),
                source_event_id=event.event_id,
                tenant_id=event.tenant_id,
                acknowledged_at=datetime.now(UTC),
            )
            await redis.xadd(
                identity_event_ack_stream,
                {"payload": acknowledgement.model_dump_json()},
            )
    except Exception:
        logger.exception("Billing event processing failed")
        return
    await redis.xack(stream, consumer_group, message_id)


async def consume_pending(
    redis: Redis,
    unit_of_work: PostgresBillingUnitOfWork,
    identity_event_stream: str,
    inference_event_stream: str,
    consumer_group: str,
    consumer_name: str,
    claim_idle_ms: int,
    batch_size: int,
    trial_daily_request_limit: int,
    identity_event_ack_stream: str,
) -> None:
    for stream in event_streams(identity_event_stream, inference_event_stream):
        cursor = "0-0"
        while True:
            result = cast(
                tuple[str, list[tuple[str, dict[str, str]]], list[str]],
                await redis.xautoclaim(
                    stream,
                    consumer_group,
                    consumer_name,
                    claim_idle_ms,
                    start_id=cursor,
                    count=batch_size,
                ),
            )
            cursor, messages, _ = result
            for message_id, fields in messages:
                await consume_message(
                    redis,
                    unit_of_work,
                    consumer_group,
                    trial_daily_request_limit,
                    identity_event_ack_stream,
                    stream,
                    message_id,
                    fields,
                )
            if cursor == "0-0":
                break


async def consume_new(
    redis: Redis,
    unit_of_work: PostgresBillingUnitOfWork,
    identity_event_stream: str,
    inference_event_stream: str,
    consumer_group: str,
    consumer_name: str,
    block_ms: int,
    batch_size: int,
    trial_daily_request_limit: int,
    identity_event_ack_stream: str,
) -> None:
    result = cast(
        list[tuple[str, list[tuple[str, dict[str, str]]]]] | None,
        await redis.xreadgroup(
            consumer_group,
            consumer_name,
            {
                stream: ">"
                for stream in event_streams(
                    identity_event_stream, inference_event_stream
                )
            },
            count=batch_size,
            block=block_ms,
        ),
    )
    for stream, messages in result or []:
        for message_id, fields in messages:
            await consume_message(
                redis,
                unit_of_work,
                consumer_group,
                trial_daily_request_limit,
                identity_event_ack_stream,
                stream,
                message_id,
                fields,
            )


async def run(
    unit_of_work: PostgresBillingUnitOfWork,
    redis_url: str,
    identity_event_stream: str,
    inference_event_stream: str,
    consumer_group: str,
    consumer_name: str,
    block_ms: int,
    claim_idle_ms: int,
    batch_size: int,
    identity_event_ack_stream: str,
    trial_daily_request_limit: int,
) -> None:
    async with AsyncExitStack() as stack:
        redis = Redis.from_url(redis_url, decode_responses=True)  # pyright: ignore[reportUnknownMemberType]
        stack.push_async_callback(redis.aclose)
        await ensure_consumer_group(
            redis, identity_event_stream, inference_event_stream, consumer_group
        )
        while True:
            await consume_pending(
                redis,
                unit_of_work,
                identity_event_stream,
                inference_event_stream,
                consumer_group,
                consumer_name,
                claim_idle_ms,
                batch_size,
                trial_daily_request_limit,
                identity_event_ack_stream,
            )
            await consume_new(
                redis,
                unit_of_work,
                identity_event_stream,
                inference_event_stream,
                consumer_group,
                consumer_name,
                block_ms,
                batch_size,
                trial_daily_request_limit,
                identity_event_ack_stream,
            )
