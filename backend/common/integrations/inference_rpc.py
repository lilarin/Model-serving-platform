import asyncio
import logging
from collections.abc import AsyncIterator
from typing import Self

import aio_pika
from aio_pika.abc import (
    AbstractChannel,
    AbstractExchange,
    AbstractIncomingMessage,
    AbstractQueue,
)
from common.enums.messaging import INFERENCE_REQUESTS_QUEUE
from common.schemas.inference_messages import InferenceReply, InferenceRequest

logger = logging.getLogger(__name__)


class InferenceRpc:
    def __init__(self, channel: AbstractChannel, exchange: AbstractExchange) -> None:
        self._channel = channel
        self._exchange = exchange
        self._reply_queue: AbstractQueue | None = None
        self._consumer_tag: str | None = None
        self._pending: dict[
            str, asyncio.Queue[AbstractIncomingMessage | None]
        ] = {}
        self._start_lock = asyncio.Lock()

    async def __aenter__(self) -> Self:
        await self._start()
        return self

    async def __aexit__(self, *_: object) -> None:
        await self._close()

    async def _start(self) -> None:
        async with self._start_lock:
            if self._reply_queue is not None:
                return
            queue = await self._channel.declare_queue(exclusive=True, auto_delete=True)
            try:
                consumer_tag = await queue.consume(self._handle_reply)
            except BaseException:
                await queue.delete()
                raise
            self._reply_queue = queue
            self._consumer_tag = consumer_tag

    async def _close(self) -> None:
        queue, consumer_tag = self._reply_queue, self._consumer_tag
        self._reply_queue = None
        self._consumer_tag = None
        if queue is not None:
            if consumer_tag is not None:
                await queue.cancel(consumer_tag)
            for pending in list(self._pending.values()):
                pending.put_nowait(None)
            self._pending.clear()
            await queue.delete()

    async def request(
        self, request: InferenceRequest, timeout: float
    ) -> InferenceReply:
        replies = await self._register(request)
        try:
            await self._publish(request)
            async with asyncio.timeout(timeout):
                message = await replies.get()
                if message is None:
                    raise ConnectionError("inference reply consumer closed")
                self._validate_correlation(
                    message.correlation_id, str(request.task_id)
                )
                return InferenceReply.model_validate_json(message.body)
        finally:
            self._pending.pop(str(request.task_id), None)

    async def open_stream(
        self, request: InferenceRequest
    ) -> AsyncIterator[InferenceReply]:
        async def replies() -> AsyncIterator[InferenceReply]:
            pending = await self._register(request)
            try:
                await self._publish(request)
                while True:
                    message = await pending.get()
                    if message is None:
                        raise ConnectionError("inference reply consumer closed")
                    self._validate_correlation(
                        message.correlation_id, str(request.task_id)
                    )
                    reply = InferenceReply.model_validate_json(message.body)
                    yield reply
                    if reply.kind in {"completed", "error"}:
                        return
            finally:
                self._pending.pop(str(request.task_id), None)

        return replies()

    async def _register(
        self, request: InferenceRequest
    ) -> asyncio.Queue[AbstractIncomingMessage | None]:
        if self._reply_queue is None:
            raise RuntimeError("inference request/reply must be used within async with")
        correlation_id = str(request.task_id)
        if correlation_id in self._pending:
            raise ValueError("duplicate inference task correlation id")
        replies: asyncio.Queue[AbstractIncomingMessage | None] = asyncio.Queue()
        self._pending[correlation_id] = replies
        return replies

    async def _publish(self, request: InferenceRequest) -> None:
        queue = self._reply_queue
        if queue is None:
            raise RuntimeError("inference reply consumer is not running")
        await self._exchange.publish(
            aio_pika.Message(
                body=request.model_dump_json().encode(),
                content_type="application/json",
                correlation_id=str(request.task_id),
                reply_to=queue.name,
                delivery_mode=aio_pika.DeliveryMode.PERSISTENT,
            ),
            routing_key=INFERENCE_REQUESTS_QUEUE,
            mandatory=True,
        )

    async def _handle_reply(self, message: AbstractIncomingMessage) -> None:
        correlation_id = message.correlation_id
        pending = self._pending.get(correlation_id or "")
        if pending is None:
            logger.warning(
                "Discarding inference reply with unknown correlation id %s",
                correlation_id,
            )
            await message.ack()
            return
        await pending.put(message)
        await message.ack()

    @staticmethod
    def _validate_correlation(correlation_id: str | None, expected: str) -> None:
        if correlation_id != expected:
            raise ValueError("inference reply correlation mismatch")
