import asyncio
from contextlib import AsyncExitStack

import httpx
from arq import create_pool
from arq.connections import RedisSettings
from redis.asyncio import Redis
from tortoise import Tortoise

from app.config import get_settings
from app.database import database_config
from entrypoints.task_operations import inference_task_operations
from src.integrations.service_clients import BillingClient
from src.tasks.publisher import run


async def main() -> None:
    settings = get_settings()
    async with AsyncExitStack() as stack:
        await Tortoise.init(config=database_config(settings.database_url))
        stack.push_async_callback(Tortoise.close_connections)
        redis = Redis.from_url(  # pyright: ignore[reportUnknownMemberType]
            settings.redis_url,
            decode_responses=True,
            socket_timeout=settings.request_timeout_seconds,
            socket_connect_timeout=settings.request_timeout_seconds,
        )
        stack.push_async_callback(redis.aclose)
        queue = await create_pool(RedisSettings.from_dsn(settings.redis_url))
        stack.push_async_callback(queue.aclose)
        billing_http = await stack.enter_async_context(
            httpx.AsyncClient(
                base_url=settings.billing_url,
                headers={
                    "Authorization": (
                        f"Bearer {settings.internal_auth_secret.get_secret_value()}"
                    )
                },
                timeout=settings.request_timeout_seconds,
            )
        )
        await run(
            inference_task_operations(),
            redis,
            queue,
            BillingClient(billing_http),
            settings.event_stream,
            settings.outbox_lease_seconds,
            settings.terminal_outbox_replay_interval_seconds,
            settings.outbox_retry_seconds,
        )


if __name__ == "__main__":
    asyncio.run(main())
