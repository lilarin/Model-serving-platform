from uuid import UUID

import httpx
from common.schemas.billing import (
    BillableReserveRequest,
    BillingReleaseRequest,
    BillingReleaseResponse,
    BillingReserveResponse,
    BillingSettleRequest,
    BillingSettleResponse,
    TrialReserveRequest,
)
from common.schemas.catalog import DeploymentDirectoryResponse, DeploymentRate
from common.schemas.credentials import (
    CredentialResolveRequest,
    CredentialResolveResponse,
)
from common.schemas.responses import UniformResponseSchema
from common.schemas.runtime import (
    DeploymentInferenceSnapshot,
    RuntimeTokenizeRequest,
    RuntimeTokenizeResponse,
)


class CatalogClient:
    def __init__(
        self, http: httpx.AsyncClient, runtime_http: httpx.AsyncClient
    ) -> None:
        self.http = http
        self.runtime_http = runtime_http

    async def deployment_directory(
        self, tenant_id: UUID
    ) -> DeploymentDirectoryResponse:
        response = await self.http.get(
            f"/api/v1/deployments/directory/tenants/{tenant_id}"
        )
        response.raise_for_status()
        return (
            UniformResponseSchema[DeploymentDirectoryResponse]
            .model_validate_json(response.content)
            .data
        )

    async def snapshot(
        self, tenant_id: UUID, deployment_id: UUID
    ) -> DeploymentInferenceSnapshot:
        response = await self.http.get(
            f"/api/v1/deployments/{deployment_id}/inference-snapshot",
            params={"tenant_id": str(tenant_id)},
        )
        response.raise_for_status()
        return (
            UniformResponseSchema[DeploymentInferenceSnapshot]
            .model_validate_json(response.content)
            .data
        )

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
        response = await self.runtime_http.post(
            "/api/v1/runtime/tokenize", json=request.model_dump(mode="json")
        )
        response.raise_for_status()
        return (
            UniformResponseSchema[RuntimeTokenizeResponse]
            .model_validate_json(response.content)
            .data.count
        )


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
        response.raise_for_status()
        return (
            UniformResponseSchema[CredentialResolveResponse]
            .model_validate_json(response.content)
            .data
        )


class BillingClient:
    def __init__(self, http: httpx.AsyncClient) -> None:
        self.http = http

    async def rates(self) -> list[DeploymentRate]:
        response = await self.http.get("/api/v1/billing/rates")
        response.raise_for_status()
        return (
            UniformResponseSchema[list[DeploymentRate]]
            .model_validate_json(response.content)
            .data
        )

    async def reserve(
        self, payload: BillableReserveRequest | TrialReserveRequest
    ) -> BillingReserveResponse:
        response = await self.http.post(
            "/api/v1/billing/reserve", json=payload.model_dump(mode="json")
        )
        response.raise_for_status()
        return (
            UniformResponseSchema[BillingReserveResponse]
            .model_validate_json(response.content)
            .data
        )

    async def settle(self, payload: BillingSettleRequest) -> BillingSettleResponse:
        response = await self.http.post(
            "/api/v1/billing/settle", json=payload.model_dump(mode="json")
        )
        response.raise_for_status()
        return (
            UniformResponseSchema[BillingSettleResponse]
            .model_validate_json(response.content)
            .data
        )

    async def release(self, payload: BillingReleaseRequest) -> BillingReleaseResponse:
        response = await self.http.post(
            "/api/v1/billing/release", json=payload.model_dump(mode="json")
        )
        response.raise_for_status()
        return (
            UniformResponseSchema[BillingReleaseResponse]
            .model_validate_json(response.content)
            .data
        )
