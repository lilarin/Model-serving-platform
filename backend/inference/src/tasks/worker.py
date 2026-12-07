import logging
from collections.abc import AsyncIterator
from contextlib import AsyncExitStack, asynccontextmanager

import aio_pika
from aio_pika import ExchangeType
from aio_pika.abc import (
    AbstractChannel,
    AbstractExchange,
    AbstractIncomingMessage,
    AbstractRobustConnection,
)
from common.enums.messaging import EXCHANGE_NAME, INFERENCE_REQUESTS_QUEUE
from common.integrations.rabbitmq import declare_retryable_queue, retry_or_dead_letter
from common.schemas.inference_messages import InferenceReply, InferenceRequest

from src.integrations.runtime import RuntimeClient
from src.integrations.service_clients import BillingClient
from src.tasks.execution import execute

logger = logging.getLogger(__name__)


async def handle(
    channel: AbstractChannel,
    message: AbstractIncomingMessage,
    runtime: RuntimeClient,
    billing: BillingClient,
    dead_exchange: AbstractExchange,
    max_attempts: int,
) -> None:
    try:
        request = InferenceRequest.model_validate_json(message.body)
        await _deliver_replies(channel, message, execute(request, runtime, billing))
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


async def _deliver_replies(
    channel: AbstractChannel,
    message: AbstractIncomingMessage,
    replies: AsyncIterator[InferenceReply],
) -> None:
    try:
        try:
            reply = await anext(replies)
        except StopAsyncIteration:
            return
        while True:
            try:
                await _reply(channel, message, reply)
            except Exception as error:
                try:
                    reply = await replies.athrow(error)
                except StopAsyncIteration:
                    return
            else:
                try:
                    reply = await anext(replies)
                except StopAsyncIteration:
                    return
    finally:
        await replies.aclose()


async def _reply(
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
