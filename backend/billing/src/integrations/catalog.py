import httpx
from common.schemas.catalog import (
    DeploymentDirectoryResponse,
)
from common.schemas.responses import UniformResponseSchema


class CatalogClient:
    def __init__(self, http: httpx.AsyncClient) -> None:
        self._http = http

    async def public_deployments(self) -> DeploymentDirectoryResponse:
        response = await self._http.get(
            "/api/v1/deployments/directory/public"
        )
        response.raise_for_status()
        return (
            UniformResponseSchema[DeploymentDirectoryResponse]
            .model_validate_json(response.content)
            .data
        )

