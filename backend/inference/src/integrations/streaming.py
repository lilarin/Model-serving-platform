from uuid import UUID

from redis.asyncio import Redis
from redis.asyncio.client import PubSub


class TaskStreamNotifier:
    def __init__(self, redis: Redis, event_stream: str) -> None:
        self._redis = redis
        self._event_stream = event_stream

    async def publish(self, task_id: UUID) -> None:
        await self._redis.publish(  # pyright: ignore[reportUnknownMemberType]
            self.channel(task_id), "changed"
        )

    async def ready(self) -> None:
        await self._redis.ping()  # pyright: ignore[reportUnknownMemberType]

    async def subscribe(self, task_id: UUID) -> PubSub:
        pubsub = self._redis.pubsub()  # pyright: ignore[reportUnknownMemberType]
        await pubsub.subscribe(  # pyright: ignore[reportUnknownMemberType]
            self.channel(task_id)
        )
        return pubsub

    def channel(self, task_id: UUID) -> str:
        return f"{self._event_stream}:task:{task_id}:events"
