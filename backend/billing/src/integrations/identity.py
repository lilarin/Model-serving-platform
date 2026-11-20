import httpx
from common.schemas.credentials import (
    CredentialResolveRequest,
    CredentialResolveResponse,
)
from common.schemas.responses import UniformResponseSchema


class IdentityClient:
    def __init__(self, http: httpx.AsyncClient) -> None:
        self._http = http

    async def resolve(self, credential: str) -> CredentialResolveResponse:
        response = await self._http.post(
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

