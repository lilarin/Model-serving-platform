import httpx
from common.schemas.credentials import CredentialRejected, CredentialResolved
from fastapi import Header, HTTPException, Request, status


async def current_credential(
    request: Request, authorization: str = Header()
) -> CredentialResolved:
    scheme, separator, credential = authorization.partition(" ")
    if scheme.lower() != "bearer" or not separator or not credential:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="unauthorized"
        )
    try:
        result = await request.app.state.runtime.identity.resolve(credential)
    except (httpx.HTTPError, ValueError) as error:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="identity service unavailable",
        ) from error
    if isinstance(result, CredentialRejected):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="unauthorized"
        )
    if not isinstance(result, CredentialResolved):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="unauthorized"
        )
    return result
