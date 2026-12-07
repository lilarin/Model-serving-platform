import math
from collections.abc import Callable, Mapping
from uuid import UUID

import httpx
from common.middlewares.error_handlers import uniform_error_response
from common.schemas.credentials import CredentialRejected
from fastapi import FastAPI, Request, status
from redis.asyncio import Redis
from redis.exceptions import RedisError, WatchError
from starlette.responses import Response
from starlette.types import ASGIApp, Receive, Scope, Send


async def _check_api_rate_limit(
    redis: Redis,
    tenant_id: UUID,
    rate_per_minute: int,
    burst: int,
) -> float | None:
    key = f"workspace-api-rate:tat:{tenant_id}"
    interval_us = math.ceil(60_000_000 / rate_per_minute)
    burst_tolerance_us = (burst - 1) * interval_us

    while True:
        try:
            async with redis.pipeline(transaction=True) as pipe:
                await pipe.watch(key)
                seconds, microseconds = await pipe.time()
                now_us = seconds * 1_000_000 + microseconds
                stored_tat = await pipe.get(key)
                theoretical_arrival_us = int(stored_tat) if stored_tat else now_us
                earliest_admission_us = theoretical_arrival_us - burst_tolerance_us

                if now_us < earliest_admission_us:
                    return (earliest_admission_us - now_us) / 1_000_000

                next_arrival_us = max(now_us, theoretical_arrival_us) + interval_us
                ttl_ms = math.ceil((next_arrival_us - now_us) / 1_000)
                pipe.multi()
                pipe.set(key, str(next_arrival_us), px=ttl_ms)
                await pipe.execute()
                return None
        except WatchError:
            continue


class ApiRateLimitMiddleware:
    def __init__(
        self,
        app: ASGIApp,
        error_formatter: Callable[
            [int, str, Mapping[str, str] | None], Response
        ] = uniform_error_response,
    ) -> None:
        self.app = app
        self.error_formatter = error_formatter

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        request = Request(scope, receive)
        authorization = request.headers.get("authorization", "")
        scheme, separator, credential = authorization.partition(" ")
        if scheme != "Bearer" or not separator or not credential:
            await self.app(scope, receive, send)
            return

        runtime = request.app.state.runtime
        try:
            identity = await runtime.identity.resolve(credential)
        except (httpx.HTTPError, ValueError):
            request.state.identity_unavailable = True
            await self.app(scope, receive, send)
            return
        if isinstance(identity, CredentialRejected):
            await self.app(scope, receive, send)
            return

        request.state.identity = identity
        try:
            wait_seconds = await _check_api_rate_limit(
                runtime.redis,
                identity.tenant_id,
                runtime.settings.workspace_api_rate_per_minute,
                runtime.settings.workspace_api_burst,
            )
        except RedisError:
            response = self.error_formatter(
                status.HTTP_503_SERVICE_UNAVAILABLE,
                "rate limit service unavailable",
            )
            await response(scope, receive, send)
            return
        if wait_seconds is not None:
            response = self.error_formatter(
                status.HTTP_429_TOO_MANY_REQUESTS,
                "workspace API rate limit exceeded",
                {"Retry-After": str(max(1, math.ceil(wait_seconds)))},
            )
            await response(scope, receive, send)
            return

        await self.app(scope, receive, send)


def install_rate_limit(
    application: FastAPI,
    error_formatter: Callable[
        [int, str, Mapping[str, str] | None], Response
    ] = uniform_error_response,
) -> None:
    application.add_middleware(
        ApiRateLimitMiddleware, error_formatter=error_formatter
    )
