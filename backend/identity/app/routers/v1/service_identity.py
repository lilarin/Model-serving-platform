import hmac
from typing import Annotated
from uuid import UUID

from common.middlewares.response_wrapper import wrap_response
from common.schemas.credentials import (
    CredentialResolveRequest,
    CredentialResolveResponse,
)
from common.schemas.identity import TenantAccountLookupResponse, TenantAccountResponse
from common.schemas.responses import UniformResponseSchema
from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.dependencies.services import credential_service, identity_service
from src.services.credential_resolution import CredentialResolutionService
from src.services.identity import IdentityService

router = APIRouter()
bearer = HTTPBearer(auto_error=False)


async def authorize_service_request(
    request: Request,
    auth: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
) -> None:
    supplied = auth.credentials if auth is not None else ""
    expected = request.app.state.settings.internal_secret.get_secret_value()
    if not hmac.compare_digest(supplied.encode(), expected.encode()):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="unauthorized",
            headers={"WWW-Authenticate": "Bearer"},
        )


@router.post(
    "/credentials/resolve",
    response_model=UniformResponseSchema[CredentialResolveResponse],
)
@wrap_response
async def resolve(
    payload: CredentialResolveRequest,
    service: CredentialResolutionService = Depends(credential_service),
) -> CredentialResolveResponse:
    return await service.resolve(payload.credential)


@router.get(
    "/tenants/{tenant_id}",
    response_model=UniformResponseSchema[TenantAccountLookupResponse],
)
@wrap_response
async def tenant_account(
    tenant_id: UUID,
    service: IdentityService = Depends(identity_service),
) -> TenantAccountLookupResponse:
    account = await service.tenant_account(tenant_id)
    data = TenantAccountLookupResponse(
        schema_version="v1",
        account=(
            TenantAccountResponse(
                schema_version="v1", tenant_id=account.tenant_id, email=account.email
            )
            if account is not None
            else None
        ),
    )
    return data
