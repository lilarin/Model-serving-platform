from collections.abc import AsyncGenerator
from contextlib import AsyncExitStack, asynccontextmanager
from dataclasses import dataclass

import httpx

from app.config import Settings
from src.integrations.services import (
    BillingClient,
    CatalogClient,
    IdentityClient,
    InferenceClient,
)


@dataclass(slots=True)
class Runtime:
    settings: Settings
    identity: IdentityClient
    catalog: CatalogClient
    billing: BillingClient
    inference: InferenceClient


@asynccontextmanager
async def open_runtime(settings: Settings) -> AsyncGenerator[Runtime, None]:
    async with AsyncExitStack() as stack:
        clients: dict[str, httpx.AsyncClient] = {}
        for service, base_url, secret in (
            ("identity", settings.identity_url, settings.identity_internal_secret),
            ("catalog", settings.catalog_url, settings.catalog_internal_secret),
            ("billing", settings.billing_url, settings.billing_internal_secret),
            ("inference", settings.inference_url, settings.inference_internal_secret),
        ):
            clients[service] = await stack.enter_async_context(
                httpx.AsyncClient(
                    base_url=base_url,
                    headers={"Authorization": f"Bearer {secret.get_secret_value()}"},
                    timeout=settings.request_timeout_seconds,
                )
            )
        yield Runtime(
            settings=settings,
            identity=IdentityClient(clients["identity"]),
            catalog=CatalogClient(clients["catalog"]),
            billing=BillingClient(clients["billing"]),
            inference=InferenceClient(clients["inference"]),
        )
