from typing import Annotated
from uuid import UUID

from common.schemas.credentials import CredentialResolved
from fastapi import Depends, HTTPException, Request, status


async def resolve_identity(request: Request) -> CredentialResolved:
    identity = getattr(request.state, "identity", None)
    if identity is None:
        if getattr(request.state, "identity_unavailable", False):
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="identity service unavailable",
            )
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="unauthorized",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return identity


async def tenant_id(
    identity: Annotated[CredentialResolved, Depends(resolve_identity)],
) -> UUID:
    return identity.tenant_id
