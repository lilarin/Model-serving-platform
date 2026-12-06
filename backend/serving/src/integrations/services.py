from typing import Any
from uuid import UUID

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

    async def models(self, authorization: str) -> httpx.Response:
        return await self.http.get(
            "/api/v1/models", headers={"Authorization": authorization}
        )

    async def chat_completions(
        self, body: bytes, authorization: str, stream: bool
    ) -> httpx.Response:
        request = self.http.build_request(
            "POST",
            "/api/v1/chat/completions",
            content=body,
            headers={
                "Authorization": authorization,
                "Content-Type": "application/json",
            },
            timeout=None,
        )
        return await self.http.send(request, stream=stream)
