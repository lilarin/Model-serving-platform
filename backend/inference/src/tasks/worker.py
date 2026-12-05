import logging
from collections.abc import AsyncIterator
from contextlib import AsyncExitStack, asynccontextmanager
from datetime import UTC, datetime

import aio_pika
from aio_pika import ExchangeType
from aio_pika.abc import (
    AbstractChannel,
    AbstractExchange,
    AbstractIncomingMessage,
    AbstractRobustConnection,
)
from common.enums.billing import ReservationOperation, ReservationReleaseReason
from common.enums.messaging import EXCHANGE_NAME, INFERENCE_REQUESTS_QUEUE
from common.integrations.rabbitmq import declare_retryable_queue, retry_or_dead_letter
from common.schemas.billing import (
    BillableReserveRequest,
    BillingReleaseRequest,
    BillingSettleRequest,
    ReservationRejected,
    TrialReserveRequest,
)

from src.integrations.runtime import RuntimeClient
from src.integrations.service_clients import BillingClient
from src.schemas.request import InferenceReply, InferenceRequest
from src.schemas.streaming import StreamCompleted, StreamDelta
from src.schemas.tasks import ChatInput

logger = logging.getLogger(__name__)


async def reply(
    channel: AbstractChannel,
    message: AbstractIncomingMessage,
    payload: InferenceReply,
) -> None:
    await channel.default_exchange.publish(
        aio_pika.Message(
            body=payload.model_dump_json().encode(),
            correlation_id=message.correlation_id,
            content_type="application/json",
            delivery_mode=aio_pika.DeliveryMode.NOT_PERSISTENT,
        ),
        routing_key=message.reply_to,
    )


async def process(
    channel: AbstractChannel,
    message: AbstractIncomingMessage,
    runtime: RuntimeClient,
    billing: BillingClient,
) -> None:
    request = InferenceRequest.model_validate_json(message.body)
    if request.operation == ReservationOperation.TRIAL:
        reservation_request = TrialReserveRequest(
            schema_version="v1",
            operation=ReservationOperation.TRIAL,
            task_id=request.task_id,
            tenant_id=request.tenant_id,
            deployment_id=request.deployment_id,
            deployment_name=request.deployment_name,
            accepted_at=request.accepted_at,
            input_tokens=request.input_tokens,
        )
    else:
        reservation_request = BillableReserveRequest(
            schema_version="v1",
            operation=ReservationOperation.BILLABLE,
            task_id=request.task_id,
            tenant_id=request.tenant_id,
            deployment_id=request.deployment_id,
            deployment_name=request.deployment_name,
            accepted_at=request.accepted_at,
            input_tokens=request.input_tokens,
            max_output_tokens=request.generation.max_output_tokens,
        )
    reservation = await billing.reserve(reservation_request)
    if isinstance(reservation, ReservationRejected):
        await reply(
            channel,
            message,
            InferenceReply(
                kind="error",
                code=reservation.reason.value,
                message=reservation.reason.value,
            ),
        )
        return
    snapshot = request.snapshot.model_dump(mode="json")
    input_data = request.input.model_dump(mode="json")
    generation = request.generation.model_dump()
    try:
        if isinstance(request.input, ChatInput) and request.input.stream:
            usage: StreamCompleted | None = None
            async for event in runtime.stream_generate(
                snapshot, input_data, generation
            ):
                if isinstance(event, StreamDelta):
                    await reply(
                        channel,
                        message,
                        InferenceReply(kind="delta", content=event.content),
                    )
                else:
                    usage = event
            if usage is None:
                raise RuntimeError("runtime did not return final usage")
            output = None
            input_tokens, output_tokens = usage.input_tokens, usage.output_tokens
        else:
            output, input_tokens, output_tokens = await runtime.generate(
                snapshot, input_data, generation
            )
        completed_at = datetime.now(UTC)
        await billing.settle(
            BillingSettleRequest(
                schema_version="v1",
                task_id=request.task_id,
                tenant_id=request.tenant_id,
                input_tokens=input_tokens,
                output_tokens=output_tokens,
                completed_at=completed_at,
            )
        )
        await reply(
            channel,
            message,
            InferenceReply(
                kind="completed",
                output=output,
                input_tokens=input_tokens,
                output_tokens=output_tokens,
                completed_at=completed_at,
            ),
        )
    except Exception as error:
        await billing.release(
            BillingReleaseRequest(
                schema_version="v1",
                task_id=request.task_id,
                tenant_id=request.tenant_id,
                reason=ReservationReleaseReason.TASK_FAILED,
                completed_at=datetime.now(UTC),
            )
        )
        await reply(
            channel,
            message,
            InferenceReply(kind="error", code="inference_failed", message=str(error)),
        )


async def handle(
    channel: AbstractChannel,
    message: AbstractIncomingMessage,
    runtime: RuntimeClient,
    billing: BillingClient,
    dead_exchange: AbstractExchange,
    max_attempts: int,
) -> None:
    try:
        await process(channel, message, runtime, billing)
    except Exception:
        logger.exception("Inference request failed before completion")
        await retry_or_dead_letter(
            message,
            INFERENCE_REQUESTS_QUEUE,
            dead_exchange,
            max_attempts,
        )
    else:
        await message.ack()


@asynccontextmanager
async def consume_requests(
    connection: AbstractRobustConnection,
    runtime: RuntimeClient,
    billing: BillingClient,
    retry_delay_seconds: int,
    max_attempts: int,
) -> AsyncIterator[None]:
    async with AsyncExitStack() as stack:
        channel = await connection.channel()
        stack.push_async_callback(channel.close)
        await channel.set_qos(prefetch_count=1)
        exchange = await channel.declare_exchange(
            EXCHANGE_NAME, ExchangeType.TOPIC, durable=True
        )
        queue, dead_exchange = await declare_retryable_queue(
            channel,
            exchange,
            INFERENCE_REQUESTS_QUEUE,
            INFERENCE_REQUESTS_QUEUE,
            retry_delay_seconds,
        )
        consumer_tag = await queue.consume(
            lambda message: handle(
                channel, message, runtime, billing, dead_exchange, max_attempts
            )
        )
        stack.push_async_callback(queue.cancel, consumer_tag)
        yield
