import hmac
from typing import Annotated

import httpx
from common.enums.credentials import CredentialRole
from common.schemas.credentials import CredentialRejected
from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.dataclasses.request_identity import RequestIdentity
from app.runtime import CatalogRuntime
from src.repositories.catalog import PostgresCatalogRepository
from src.services.catalog import CatalogService
from src.services.model_runtime import ModelRuntimeController

bearer = HTTPBearer(auto_error=False)


def model_runtime_controller(request: Request) -> ModelRuntimeController:
    runtime: CatalogRuntime = request.app.state.runtime
    return runtime.model_runtime_controller


def catalog_service(request: Request) -> CatalogService:
    return CatalogService(PostgresCatalogRepository())


async def request_identity(
    request: Request,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
) -> RequestIdentity:
    if credentials is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="unauthenticated",
            headers={"WWW-Authenticate": "Bearer"},
        )
    runtime: CatalogRuntime = request.app.state.runtime
    try:
        resolution = await runtime.identity_client.resolve_credential(
            credentials.credentials
        )
    except httpx.HTTPError as error:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="identity service is unavailable",
        ) from error
    if isinstance(resolution, CredentialRejected):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="unauthenticated",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return RequestIdentity(
        credential_id=resolution.credential_id,
        account_id=resolution.account_id,
        tenant_id=resolution.tenant_id,
        role=resolution.role,
    )


async def require_admin(
    identity: Annotated[RequestIdentity, Depends(request_identity)],
) -> RequestIdentity:
    if identity.role != CredentialRole.ADMIN:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="administrator role required",
        )
    return identity


async def authorize_service_request(
    request: Request,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
) -> None:
    runtime: CatalogRuntime = request.app.state.runtime
    expected = runtime.settings.internal_secret.get_secret_value()
    supplied = credentials.credentials if credentials is not None else ""
    if not hmac.compare_digest(supplied.encode(), expected.encode()):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="unauthorized",
            headers={"WWW-Authenticate": "Bearer"},
        )
