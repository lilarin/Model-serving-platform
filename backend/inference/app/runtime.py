from collections.abc import AsyncGenerator
from contextlib import AsyncExitStack, asynccontextmanager
from dataclasses import dataclass

import httpx
from redis.asyncio import Redis
from tortoise.contrib.fastapi import RegisterTortoise

from app.config import Settings
from app.database import database_config
from src.integrations.service_clients import (
    BillingClient,
    CatalogClient,
    IdentityClient,
)
from src.integrations.streaming import TaskStreamNotifier


@dataclass(slots=True)
class InferenceRuntime:
    settings: Settings
    identity: IdentityClient
    billing: BillingClient
    catalog: CatalogClient
    stream_notifier: TaskStreamNotifier


@asynccontextmanager
async def open_runtime(settings: Settings) -> AsyncGenerator[InferenceRuntime, None]:
    async with AsyncExitStack() as stack:
        await stack.enter_async_context(
            RegisterTortoise(config=database_config(settings.database_url))
        )
        headers = {
            "Authorization": (
                f"Bearer {settings.internal_auth_secret.get_secret_value()}"
            )
        }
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
        redis = Redis.from_url(  # pyright: ignore[reportUnknownMemberType]
            settings.redis_url,
            decode_responses=True,
            socket_timeout=settings.request_timeout_seconds,
            socket_connect_timeout=settings.request_timeout_seconds,
        )
        stack.push_async_callback(redis.aclose)
        yield InferenceRuntime(
            settings=settings,
            identity=IdentityClient(identity_http),
            billing=BillingClient(billing_http),
            catalog=CatalogClient(catalog_http, runtime_http),
            stream_notifier=TaskStreamNotifier(redis, settings.event_stream),
        )
