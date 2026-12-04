from aio_pika import DeliveryMode, ExchangeType, Message
from aio_pika.abc import (
    AbstractChannel,
    AbstractExchange,
    AbstractIncomingMessage,
    AbstractQueue,
)
from common.enums.messaging import (
    DEAD_LETTER_EXCHANGE_NAME,
    EXCHANGE_NAME,
    RETRY_EXCHANGE_NAME,
)


async def declare_retryable_queue(
    channel: AbstractChannel,
    exchange: AbstractExchange,
    queue_name: str,
    routing_key: str,
    retry_delay_seconds: int,
) -> tuple[AbstractQueue, AbstractExchange]:
    retry_exchange = await channel.declare_exchange(
        RETRY_EXCHANGE_NAME, ExchangeType.DIRECT, durable=True
    )
    dead_exchange = await channel.declare_exchange(
        DEAD_LETTER_EXCHANGE_NAME, ExchangeType.DIRECT, durable=True
    )
    queue = await channel.declare_queue(
        queue_name,
        durable=True,
        arguments={
            "x-dead-letter-exchange": retry_exchange.name,
            "x-dead-letter-routing-key": f"{queue_name}.retry",
        },
    )
    retry_queue = await channel.declare_queue(
        f"{queue_name}.retry",
        durable=True,
        arguments={
            "x-message-ttl": retry_delay_seconds * 1000,
            "x-dead-letter-exchange": EXCHANGE_NAME,
            "x-dead-letter-routing-key": routing_key,
        },
    )
    dead_queue = await channel.declare_queue(f"{queue_name}.dead", durable=True)
    await queue.bind(exchange, routing_key=routing_key)
    await retry_queue.bind(retry_exchange, routing_key=f"{queue_name}.retry")
    await dead_queue.bind(dead_exchange, routing_key=f"{queue_name}.dead")
    return queue, dead_exchange


async def publish_persistent(
    exchange: AbstractExchange,
    body: bytes,
    routing_key: str,
    message_id: str,
    message_type: str,
    headers: dict[str, object] | None = None,
) -> None:
    confirmed = await exchange.publish(
        Message(
            body,
            delivery_mode=DeliveryMode.PERSISTENT,
            message_id=message_id,
            type=message_type,
            headers=headers,
        ),
        routing_key=routing_key,
    )
    if confirmed is False:
        raise RuntimeError(f"RabbitMQ rejected message {message_id}")


async def retry_or_dead_letter(
    message: AbstractIncomingMessage,
    queue_name: str,
    dead_exchange: AbstractExchange,
    max_attempts: int,
) -> None:
    headers = message.headers or {}
    deaths = headers.get("x-death", [])
    attempts = next(
        (
            int(death["count"])
            for death in deaths
            if death.get("queue") == queue_name
        ),
        0,
    )
    if attempts + 1 < max_attempts:
        await message.reject(requeue=False)
        return

    await publish_persistent(
        dead_exchange,
        message.body,
        f"{queue_name}.dead",
        message.message_id or "",
        message.type or "",
        {**headers, "x-delivery-attempts": attempts + 1},
    )
    await message.ack()
