from typing import TypeAlias

import httpx
from common.schemas.credentials import (
    CredentialRejected,
    CredentialResolved,
    CredentialResolveRequest,
    CredentialResolveResponse,
)
from common.schemas.responses import UniformResponseSchema

CredentialResolution: TypeAlias = CredentialResolved | CredentialRejected


class IdentityClient:
    def __init__(
        self,
        http: httpx.AsyncClient,
        base_url: str,
        internal_secret: str,
    ) -> None:
        self._http = http
        self._base_url = base_url.rstrip("/")
        self._internal_secret = internal_secret

    async def resolve_credential(self, credential: str) -> CredentialResolution:
        response = await self._http.post(
            f"{self._base_url}/api/v1/credentials/resolve",
            headers={"Authorization": f"Bearer {self._internal_secret}"},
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
