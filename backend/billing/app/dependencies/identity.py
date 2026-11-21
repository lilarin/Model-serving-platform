from typing import Annotated

from common.enums.credentials import CredentialRole
from common.schemas.credentials import CredentialRejected
from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.dataclasses.identity import RequestIdentity

bearer = HTTPBearer(auto_error=False)


async def current_identity(
    request: Request,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
) -> RequestIdentity:
    if credentials is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="unauthenticated",
            headers={"WWW-Authenticate": "Bearer"},
        )
    identity = await request.app.state.runtime.identity_client.resolve(
        credentials.credentials
    )
    if isinstance(identity, CredentialRejected):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="unauthenticated",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return RequestIdentity(tenant_id=identity.tenant_id, role=identity.role)


async def admin_identity(
    identity: Annotated[RequestIdentity, Depends(current_identity)],
) -> RequestIdentity:
    if identity.role is not CredentialRole.ADMIN:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="forbidden")
    return identity
