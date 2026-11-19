from typing import cast

from redis.asyncio import Redis
from redis.exceptions import ResponseError

from src.dataclasses.outbox import IdentityOutboxEvent


class IdentityEventStream:
    def __init__(self, redis: Redis, stream: str) -> None:
        self._redis = redis
        self._stream = stream

    async def publish(self, event: IdentityOutboxEvent) -> None:
        await self._redis.xadd(
            self._stream,
            {
                "event_id": str(event.event_id),
                "event_type": event.event_type,
                "payload": event.payload,
                "occurred_at": event.occurred_at.isoformat(),
            },
        )


class IdentityEventAcknowledgementStream:
    def __init__(self, redis: Redis, stream: str) -> None:
        self._redis = redis
        self._stream = stream

    async def ensure_consumer_group(self, group: str) -> None:
        try:
            await self._redis.xgroup_create(
                self._stream, group, id="0-0", mkstream=True
            )
        except ResponseError as error:
            if "BUSYGROUP" not in str(error):
                raise

    async def pending_messages(
        self, group: str, consumer: str, claim_idle_ms: int, batch_size: int
    ) -> list[tuple[str, str]]:
        pending: list[tuple[str, str]] = []
        cursor = "0-0"
        while True:
            result = cast(
                tuple[str, list[tuple[str, dict[str, str]]], list[str]],
                await self._redis.xautoclaim(
                    self._stream,
                    group,
                    consumer,
                    claim_idle_ms,
                    start_id=cursor,
                    count=batch_size,
                ),
            )
            cursor, messages, _ = result
            pending.extend(
                (message_id, fields["payload"]) for message_id, fields in messages
            )
            if cursor == "0-0":
                return pending

    async def read_messages(
        self, group: str, consumer: str, batch_size: int, block_ms: int
    ) -> list[tuple[str, str]]:
        result = cast(
            list[tuple[str, list[tuple[str, dict[str, str]]]]] | None,
            await self._redis.xreadgroup(
                group,
                consumer,
                {self._stream: ">"},
                count=batch_size,
                block=block_ms,
            ),
        )
        return [
            (message_id, fields["payload"])
            for _, messages in result or []
            for message_id, fields in messages
        ]

    async def acknowledge_message(self, group: str, message_id: str) -> None:
        await self._redis.xack(self._stream, group, message_id)
