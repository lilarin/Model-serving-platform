from typing import Annotated
from uuid import UUID

import httpx
from common.schemas.credentials import CredentialRejected, CredentialResolved
from fastapi import Depends, Header, HTTPException, Request


async def resolve_identity(
    request: Request, authorization: Annotated[str, Header()]
) -> CredentialResolved:
    scheme, separator, credential = authorization.partition(" ")
    if scheme != "Bearer" or not separator or not credential:
        raise HTTPException(status_code=401, detail="unauthorized")
    try:
        result = await request.app.state.runtime.identity.resolve(credential)
    except (httpx.HTTPError, ValueError) as error:
        raise HTTPException(
            status_code=503, detail="identity service unavailable"
        ) from error
    if isinstance(result, CredentialRejected):
        raise HTTPException(status_code=401, detail="unauthorized")
    return result


async def tenant_id(
    identity: Annotated[CredentialResolved, Depends(resolve_identity)],
) -> UUID:
    return identity.tenant_id
