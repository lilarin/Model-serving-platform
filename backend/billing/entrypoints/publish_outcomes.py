import asyncio

from tortoise.context import TortoiseContext

from app.config import get_outcome_publisher_settings
from src.repositories.billing_unit_of_work import PostgresBillingUnitOfWork
from src.tasks.publish_outcomes import run


async def main() -> None:
    settings = get_outcome_publisher_settings()
    async with TortoiseContext() as database:
        await database.init(config=settings.database_config)
        await run(
            PostgresBillingUnitOfWork(),
            settings.redis_url,
            settings.billing_outcomes_stream,
            settings.outcome_publish_lease_seconds,
            settings.outcome_publish_retry_seconds,
            settings.outcome_publish_batch_size,
            settings.outcome_publish_poll_seconds,
        )


if __name__ == "__main__":
    asyncio.run(main())
