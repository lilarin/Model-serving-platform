import aio_pika
from aio_pika.abc import AbstractExchange, AbstractQueue
from common.enums.messaging import INFERENCE_REQUESTS_QUEUE

from src.schemas.request import InferenceRequest


async def submit(
    channel: aio_pika.abc.AbstractChannel,
    request: InferenceRequest,
    exchange: AbstractExchange,
) -> AbstractQueue:
    reply_queue = await channel.declare_queue(exclusive=True, auto_delete=True)
    await exchange.publish(
        aio_pika.Message(
            body=request.model_dump_json().encode(),
            content_type="application/json",
            correlation_id=str(request.task_id),
            reply_to=reply_queue.name,
            delivery_mode=aio_pika.DeliveryMode.PERSISTENT,
        ),
        routing_key=INFERENCE_REQUESTS_QUEUE,
    )
    return reply_queue
