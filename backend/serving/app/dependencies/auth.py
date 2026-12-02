import httpx
from common.schemas.credentials import CredentialRejected, CredentialResolved
from fastapi import Header, HTTPException, Request


async def current_credential(
    request: Request, authorization: str = Header()
) -> CredentialResolved:
    scheme, separator, credential = authorization.partition(" ")
    if scheme.lower() != "bearer" or not separator or not credential:
        raise HTTPException(status_code=401, detail="unauthorized")
    try:
        result = await request.app.state.runtime.identity.resolve(credential)
    except (httpx.HTTPError, ValueError) as error:
        raise HTTPException(
            status_code=503, detail="identity service unavailable"
        ) from error
    if isinstance(result, CredentialRejected):
        raise HTTPException(status_code=401, detail="unauthorized")
    if not isinstance(result, CredentialResolved):
        raise HTTPException(status_code=401, detail="unauthorized")
    return result
