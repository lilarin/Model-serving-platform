from typing import Any
from uuid import UUID

import httpx
from common.schemas.catalog import (
    DeploymentDirectoryResponse,
    DeploymentReference,
    DeploymentRate,
)
from common.schemas.credentials import (
    CredentialResolveRequest,
    CredentialResolveResponse,
)
from common.schemas.responses import UniformResponseSchema
from common.schemas.runtime import (
    DeploymentInferenceContext,
    RuntimeTokenizeRequest,
    RuntimeTokenizeResponse,
)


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

    async def inference_context(
        self, tenant_id: UUID, deployment_name: str
    ) -> DeploymentInferenceContext:
        response = await self.http.get(
            "/api/v1/deployments/inference-context",
            params={"tenant_id": str(tenant_id), "deployment_name": deployment_name},
        )
        return _data(response, DeploymentInferenceContext)

    async def tokenize(
        self, deployment_revision_id: UUID, messages: list[dict[str, str]]
    ) -> int:
        request = RuntimeTokenizeRequest.model_validate(
            {
                "schema_version": "v1",
                "deployment_revision_id": deployment_revision_id,
                "messages": messages,
            }
        )
        response = await self.http.post(
            "/api/v1/runtime/tokenize", json=request.model_dump(mode="json")
        )
        result: RuntimeTokenizeResponse = _data(response, RuntimeTokenizeResponse)
        return result.count


class BillingClient:
    def __init__(self, http: httpx.AsyncClient) -> None:
        self.http = http

    async def rates(self) -> list[DeploymentRate]:
        response = await self.http.get("/api/v1/billing/rates")
        return _data(response, list[DeploymentRate])  # type: ignore[return-value]
