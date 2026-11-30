import asyncio
from contextlib import AsyncExitStack

from redis.asyncio import Redis
from tortoise import Tortoise

from app.config import get_settings
from app.database import database_config
from entrypoints.task_operations import inference_task_operations
from src.tasks.consume_billing_outcomes import run


async def main() -> None:
    settings = get_settings()
    async with AsyncExitStack() as stack:
        await Tortoise.init(config=database_config(settings.database_url))
        stack.push_async_callback(Tortoise.close_connections)
        redis = Redis.from_url(  # pyright: ignore[reportUnknownMemberType]
            settings.redis_url,
            decode_responses=True,
        )
        stack.push_async_callback(redis.aclose)
        await run(
            inference_task_operations(),
            redis,
            settings.billing_outcomes_stream,
            settings.usage_outcome_consumer_group,
            settings.usage_outcome_claim_idle_ms,
            settings.usage_outcome_batch_size,
            settings.usage_outcome_block_ms,
            settings.billing_outcome_ack_stream,
            settings.worker_id,
        )


if __name__ == "__main__":
    asyncio.run(main())
