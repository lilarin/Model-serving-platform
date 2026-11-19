import asyncio
from uuid import uuid4

from redis.asyncio import Redis
from tortoise import Tortoise

from app.config import get_settings
from app.database import database_config
from src.integrations.streams import (
    IdentityEventAcknowledgementStream,
    IdentityEventStream,
)
from src.repositories.outbox_unit_of_work import (
    PostgresIdentityOutboxUnitOfWork,
)
from src.tasks.outbox_publisher import OutboxPublisher


async def main() -> None:
    settings = get_settings()
    await Tortoise.init(config=database_config(settings.database_url))
    redis = Redis.from_url(  # pyright: ignore[reportUnknownMemberType]
        settings.redis_url, decode_responses=True
    )
    publisher = OutboxPublisher(
        PostgresIdentityOutboxUnitOfWork(settings.outbox_batch_size),
        IdentityEventStream(redis, settings.event_stream),
        IdentityEventAcknowledgementStream(redis, settings.event_ack_stream),
        settings.outbox_retry_interval_seconds,
        settings.event_ack_consumer_group,
        f"{settings.event_ack_consumer_name}-{uuid4()}",
        settings.event_ack_claim_idle_ms,
        settings.outbox_batch_size,
        settings.event_ack_block_ms,
    )
    try:
        await publisher.run_forever()
    finally:
        await redis.aclose()
        await Tortoise.close_connections()


if __name__ == "__main__":
    asyncio.run(main())
