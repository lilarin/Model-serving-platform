import asyncio

from tortoise.context import TortoiseContext

from app.config import get_settings
from src.repositories.billing_unit_of_work import PostgresBillingUnitOfWork
from src.tasks.consume_events import run


async def main() -> None:
    settings = get_settings()
    async with TortoiseContext() as database:
        await database.init(config=settings.database_config)
        await run(
            PostgresBillingUnitOfWork(),
            settings.redis_url,
            settings.identity_event_stream,
            settings.inference_event_stream,
            settings.event_consumer_group,
            settings.event_consumer_name,
            settings.event_block_ms,
            settings.event_claim_idle_ms,
            settings.event_batch_size,
            settings.identity_event_ack_stream,
            settings.trial_daily_request_limit,
        )


if __name__ == "__main__":
    asyncio.run(main())
