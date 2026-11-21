import asyncio
import logging
from contextlib import AsyncExitStack
from datetime import UTC, datetime, timedelta
from uuid import uuid4

from redis.asyncio import Redis

from src.repositories.billing_unit_of_work import PostgresBillingUnitOfWork

logger = logging.getLogger(__name__)


async def publish_once(
    unit_of_work: PostgresBillingUnitOfWork,
    redis: Redis,
    billing_outcomes_stream: str,
    lease_seconds: int,
    retry_seconds: int,
    batch_size: int,
    owner: str,
) -> int:
    now = datetime.now(UTC)
    async with unit_of_work.transaction() as repository:
        leased = await repository.outcomes.lease(
            owner,
            now,
            now + timedelta(seconds=lease_seconds),
            batch_size,
        )

    for item in leased:
        outcome = item.outcome
        try:
            await redis.xadd(
                billing_outcomes_stream,
                {"payload": outcome.model_dump_json()},
            )
            published_at = datetime.now(UTC)
            async with unit_of_work.transaction() as repository:
                await repository.outcomes.mark_published(
                    outcome.event_id,
                    owner,
                    published_at,
                    published_at + timedelta(seconds=retry_seconds),
                )
        except Exception:
            logger.exception("Billing outcome publishing failed")
            async with unit_of_work.transaction() as repository:
                await repository.outcomes.retry(
                    outcome.event_id,
                    owner,
                    datetime.now(UTC) + timedelta(seconds=retry_seconds),
                )
    return len(leased)


async def run(
    unit_of_work: PostgresBillingUnitOfWork,
    redis_url: str,
    billing_outcomes_stream: str,
    lease_seconds: int,
    retry_seconds: int,
    batch_size: int,
    poll_seconds: float,
) -> None:
    async with AsyncExitStack() as stack:
        redis = Redis.from_url(redis_url, decode_responses=True)  # pyright: ignore[reportUnknownMemberType]
        stack.push_async_callback(redis.aclose)
        owner = str(uuid4())
        while True:
            published = await publish_once(
                unit_of_work,
                redis,
                billing_outcomes_stream,
                lease_seconds,
                retry_seconds,
                batch_size,
                owner,
            )
            if published == 0:
                await asyncio.sleep(poll_seconds)
