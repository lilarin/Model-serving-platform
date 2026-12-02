import json
from collections.abc import AsyncIterator
from typing import Any
from uuid import UUID, uuid4

import httpx
from common.schemas.catalog import (
    DeploymentDirectoryResponse,
    DeploymentRate,
    DeploymentReference,
)
from common.schemas.credentials import (
    CredentialResolveRequest,
    CredentialResolveResponse,
)
from common.schemas.inference import (
    ChatMessage,
    ChatTaskRequest,
    TaskAccepted,
    TaskResult,
    TaskStreamEvent,
)
from common.schemas.responses import UniformResponseSchema


def _data(response: httpx.Response, schema: Any) -> Any:
    response.raise_for_status()
    envelope = UniformResponseSchema[schema].model_validate_json(response.content)
    if not envelope.success:
        raise ValueError(envelope.error or "upstream request failed")
    return envelope.data


class IdentityClient:
    def __init__(self, http: httpx.AsyncClient) -> None:
        self.http = http

    async def resolve(self, credential: str) -> CredentialResolveResponse:
        response = await self.http.post(
            "/api/v1/credentials/resolve",
            json=CredentialResolveRequest(
                schema_version="v1", credential=credential
            ).model_dump(mode="json"),
        )
        return _data(response, CredentialResolveResponse)  # type: ignore[return-value]


class CatalogClient:
    def __init__(self, http: httpx.AsyncClient) -> None:
        self.http = http

    async def deployments(self, tenant_id: UUID) -> list[DeploymentReference]:
        response = await self.http.get(
            f"/api/v1/deployments/directory/tenants/{tenant_id}"
        )
        directory: DeploymentDirectoryResponse = _data(
            response, DeploymentDirectoryResponse
        )
        return directory.deployments


class BillingClient:
    def __init__(self, http: httpx.AsyncClient) -> None:
        self.http = http

    async def rates(self) -> list[DeploymentRate]:
        response = await self.http.get("/api/v1/billing/rates")
        return _data(response, list[DeploymentRate])  # type: ignore[return-value]


class InferenceClient:
    def __init__(self, http: httpx.AsyncClient) -> None:
        self.http = http

    async def create_task(
        self,
        tenant_id: UUID,
        deployment_id: UUID,
        messages: list[ChatMessage],
        max_completion_tokens: int,
        temperature: float,
        idempotency_key: str,
        stream: bool,
    ) -> TaskAccepted:
        payload = ChatTaskRequest(
            tenant_id=tenant_id,
            deployment_id=deployment_id,
            messages=messages,
            max_completion_tokens=max_completion_tokens,
            temperature=temperature,
            idempotency_key=idempotency_key,
            task_id=uuid4(),
            stream=stream,
        )
        response = await self.http.post(
            "/api/v1/inference/tasks", json=payload.model_dump(mode="json")
        )
        return _data(response, TaskAccepted)  # type: ignore[return-value]

    async def result(self, task_id: UUID, tenant_id: UUID) -> TaskResult:
        response = await self.http.get(
            f"/api/v1/inference/tasks/{task_id}/result",
            params={"tenant_id": str(tenant_id)},
            timeout=None,
        )
        return _data(response, TaskResult)  # type: ignore[return-value]

    async def events(
        self, task_id: UUID, tenant_id: UUID
    ) -> AsyncIterator[TaskStreamEvent]:
        async with self.http.stream(
            "GET",
            f"/api/v1/inference/tasks/{task_id}/events",
            params={"tenant_id": str(tenant_id)},
        ) as response:
            response.raise_for_status()
            async for line in response.aiter_lines():
                if line.startswith("data:"):
                    yield TaskStreamEvent.model_validate(json.loads(line[5:].strip()))
