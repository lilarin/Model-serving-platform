from collections.abc import AsyncGenerator
from contextlib import AsyncExitStack, asynccontextmanager
from dataclasses import dataclass

import aio_pika
import httpx
from aio_pika import ExchangeType
from aio_pika.abc import AbstractChannel, AbstractExchange, AbstractRobustConnection
from common.enums.messaging import EXCHANGE_NAME

from app.config import Settings
from src.integrations.runtime import RuntimeClient
from src.integrations.service_clients import (
    BillingClient,
    CatalogClient,
    IdentityClient,
)


@dataclass(slots=True)
class InferenceRuntime:
    settings: Settings
    identity: IdentityClient
    billing: BillingClient
    catalog: CatalogClient
    model_runtime: RuntimeClient
    rabbitmq: AbstractRobustConnection
    channel: AbstractChannel
    exchange: AbstractExchange


@asynccontextmanager
async def open_runtime(settings: Settings) -> AsyncGenerator[InferenceRuntime, None]:
    async with AsyncExitStack() as stack:
        token = settings.internal_auth_secret.get_secret_value()
        headers = {"Authorization": f"Bearer {token}"}
        identity_http = await stack.enter_async_context(
            httpx.AsyncClient(
                base_url=settings.identity_url,
                headers=headers,
                timeout=settings.request_timeout_seconds,
            )
        )
        billing_http = await stack.enter_async_context(
            httpx.AsyncClient(
                base_url=settings.billing_url,
                headers=headers,
                timeout=settings.request_timeout_seconds,
            )
        )
        catalog_http = await stack.enter_async_context(
            httpx.AsyncClient(
                base_url=settings.catalog_url,
                headers=headers,
                timeout=settings.request_timeout_seconds,
            )
        )
        runtime_http = await stack.enter_async_context(
            httpx.AsyncClient(
                base_url=settings.runtime_url,
                headers=headers,
                timeout=settings.request_timeout_seconds,
            )
        )
        rabbitmq = await aio_pika.connect_robust(
            settings.rabbitmq_url.get_secret_value()
        )
        stack.push_async_callback(rabbitmq.close)
        channel = await rabbitmq.channel(publisher_confirms=True)
        exchange = await channel.declare_exchange(
            EXCHANGE_NAME, ExchangeType.TOPIC, durable=True
        )
        yield InferenceRuntime(
            settings,
            IdentityClient(identity_http),
            BillingClient(billing_http),
            CatalogClient(catalog_http, runtime_http),
            RuntimeClient(runtime_http),
            rabbitmq,
            channel,
            exchange,
        )
