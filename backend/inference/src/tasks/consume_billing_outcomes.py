import logging
from datetime import UTC, datetime
from typing import cast
from uuid import uuid4, uuid5

from common.schemas.tasks import BillingOutcomeAcknowledged, BillingTaskOutcome
from pydantic import TypeAdapter
from redis.asyncio import Redis
from redis.exceptions import ResponseError

from src.services.task_operations import InferenceTaskOperations

outcome_adapter = TypeAdapter(BillingTaskOutcome)
logger = logging.getLogger(__name__)


async def ensure_consumer_group(
    redis: Redis, billing_outcomes_stream: str, consumer_group: str
) -> None:
    try:
        await redis.xgroup_create(
            billing_outcomes_stream,
            consumer_group,
            id="0-0",
            mkstream=True,
        )
    except ResponseError as error:
        if "BUSYGROUP" not in str(error):
            raise


async def consume_message(
    redis: Redis,
    operations: InferenceTaskOperations,
    billing_outcomes_stream: str,
    consumer_group: str,
    ack_stream: str,
    message_id: str,
    fields: dict[str, str],
) -> None:
    try:
        outcome = outcome_adapter.validate_json(fields["payload"])
        await operations.apply_billing_outcome(outcome)
        delivery_generation = outcome.delivery_generation or outcome.event_id
        acknowledgement = BillingOutcomeAcknowledged(
            schema_version="v1",
            event_type="billing.outcome_acknowledged.v1",
            event_id=uuid5(
                outcome.event_id,
                f"billing.outcome_acknowledged.v1:{delivery_generation}",
            ),
            outcome_event_id=outcome.event_id,
            delivery_generation=delivery_generation,
            task_id=outcome.task_id,
            acknowledged_at=datetime.now(UTC),
        )
    except Exception:
        logger.exception("Inference usage outcome processing failed")
        return
    await redis.xadd(
        ack_stream,
        {"payload": acknowledgement.model_dump_json()},
    )
    await redis.xack(
        billing_outcomes_stream,
        consumer_group,
        message_id,
    )


async def consume_pending(
    redis: Redis,
    operations: InferenceTaskOperations,
    billing_outcomes_stream: str,
    consumer_group: str,
    consumer: str,
    claim_idle_ms: int,
    batch_size: int,
    ack_stream: str,
) -> None:
    cursor = "0-0"
    while True:
        result = cast(
            tuple[str, list[tuple[str, dict[str, str]]], list[str]],
            await redis.xautoclaim(
                billing_outcomes_stream,
                consumer_group,
                consumer,
                claim_idle_ms,
                start_id=cursor,
                count=batch_size,
            ),
        )
        cursor, messages, _ = result
        for message_id, fields in messages:
            await consume_message(
                redis,
                operations,
                billing_outcomes_stream,
                consumer_group,
                ack_stream,
                message_id,
                fields,
            )
        if cursor == "0-0":
            break


async def consume_new(
    redis: Redis,
    operations: InferenceTaskOperations,
    billing_outcomes_stream: str,
    consumer_group: str,
    consumer: str,
    batch_size: int,
    block_ms: int,
    ack_stream: str,
) -> None:
    result = cast(
        list[tuple[str, list[tuple[str, dict[str, str]]]]] | None,
        await redis.xreadgroup(
            consumer_group,
            consumer,
            {billing_outcomes_stream: ">"},
            count=batch_size,
            block=block_ms,
        ),
    )
    for _, messages in result or []:
        for message_id, fields in messages:
            await consume_message(
                redis,
                operations,
                billing_outcomes_stream,
                consumer_group,
                ack_stream,
                message_id,
                fields,
            )


async def run(
    operations: InferenceTaskOperations,
    redis: Redis,
    billing_outcomes_stream: str,
    consumer_group: str,
    claim_idle_ms: int,
    batch_size: int,
    block_ms: int,
    ack_stream: str,
    worker_id: str,
) -> None:
    consumer = f"{worker_id}-{uuid4()}"
    await ensure_consumer_group(redis, billing_outcomes_stream, consumer_group)
    while True:
        await consume_pending(
            redis,
            operations,
            billing_outcomes_stream,
            consumer_group,
            consumer,
            claim_idle_ms,
            batch_size,
            ack_stream,
        )
        await consume_new(
            redis,
            operations,
            billing_outcomes_stream,
            consumer_group,
            consumer,
            batch_size,
            block_ms,
            ack_stream,
        )
