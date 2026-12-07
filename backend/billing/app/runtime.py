import hmac
from collections.abc import AsyncGenerator
from contextlib import AsyncExitStack, asynccontextmanager
from dataclasses import dataclass
from typing import Annotated

import httpx
from fastapi import Header, HTTPException, Request, status
from redis.asyncio import Redis
from tortoise.contrib.fastapi import RegisterTortoise

from app.config import Settings
from src.integrations.catalog import CatalogClient
from src.integrations.identity import IdentityClient


@dataclass(frozen=True)
class BillingRuntime:
    settings: Settings
    identity_client: IdentityClient
    catalog_client: CatalogClient
    redis: Redis


@asynccontextmanager
async def open_runtime(
    settings: Settings,
) -> AsyncGenerator[BillingRuntime, None]:
    async with AsyncExitStack() as stack:
        await stack.enter_async_context(
            RegisterTortoise(config=settings.database_config)
        )
        identity_client = await stack.enter_async_context(
            httpx.AsyncClient(
                base_url=settings.identity_url,
                headers={
                    "Authorization": (
                        f"Bearer {settings.internal_secret.get_secret_value()}"
                    )
                },
                timeout=settings.identity_request_timeout_seconds,
            )
        )
        catalog_http = await stack.enter_async_context(
            httpx.AsyncClient(
                base_url=settings.catalog_url,
                headers={
                    "Authorization": (
                        f"Bearer {settings.internal_secret.get_secret_value()}"
                    )
                },
                timeout=settings.identity_request_timeout_seconds,
            )
        )
        redis = Redis.from_url(settings.redis_url)
        stack.push_async_callback(redis.aclose)
        yield BillingRuntime(
            settings,
            IdentityClient(identity_client),
            CatalogClient(catalog_http),
            redis,
        )


async def authorize_service_request(
    request: Request, authorization: Annotated[str, Header()]
) -> None:
    secret = request.app.state.runtime.settings.internal_secret.get_secret_value()
    expected = f"Bearer {secret}".encode()
    if not hmac.compare_digest(authorization.encode(), expected):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED)
