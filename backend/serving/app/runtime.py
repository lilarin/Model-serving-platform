from collections.abc import AsyncGenerator
from contextlib import AsyncExitStack, asynccontextmanager
from dataclasses import dataclass

import aio_pika
import httpx
from aio_pika import ExchangeType
from common.enums.messaging import EXCHANGE_NAME
from common.integrations.inference_rpc import InferenceRpc
from redis.asyncio import Redis

from app.config import Settings
from src.integrations.services import (
    BillingClient,
    CatalogClient,
    IdentityClient,
)
from src.services.chat_completion import ChatCompletion


@dataclass(slots=True)
class Runtime:
    settings: Settings
    identity: IdentityClient
    catalog: CatalogClient
    billing: BillingClient
    redis: Redis
    chat_completion: ChatCompletion


@asynccontextmanager
async def open_runtime(settings: Settings) -> AsyncGenerator[Runtime, None]:
    async with AsyncExitStack() as stack:
        identity_http = await stack.enter_async_context(
            httpx.AsyncClient(
                base_url=settings.identity_url,
                headers={
                    "Authorization": (
                        f"Bearer {settings.internal_auth_secret.get_secret_value()}"
                    )
                },
                timeout=settings.request_timeout_seconds,
            )
        )
        catalog_http = await stack.enter_async_context(
            httpx.AsyncClient(
                base_url=settings.catalog_url,
                headers={
                    "Authorization": (
                        f"Bearer {settings.internal_auth_secret.get_secret_value()}"
                    )
                },
                timeout=settings.request_timeout_seconds,
            )
        )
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
        redis = Redis.from_url(settings.redis_url, decode_responses=True)
        stack.push_async_callback(redis.aclose)
        rabbitmq = await aio_pika.connect_robust(
            settings.rabbitmq_url.get_secret_value()
        )
        stack.push_async_callback(rabbitmq.close)
        channel = await rabbitmq.channel(publisher_confirms=True)
        stack.push_async_callback(channel.close)
        exchange = await channel.declare_exchange(
            EXCHANGE_NAME, ExchangeType.TOPIC, durable=True
        )
        identity = IdentityClient(identity_http)
        catalog = CatalogClient(catalog_http)
        billing = BillingClient(billing_http)
        inference = await stack.enter_async_context(
            InferenceRpc(channel, exchange)
        )
        yield Runtime(
            settings=settings,
            identity=identity,
            catalog=catalog,
            billing=billing,
            redis=redis,
            chat_completion=ChatCompletion(
                catalog,
                inference,
                settings.inference_timeout_seconds,
            ),
        )
