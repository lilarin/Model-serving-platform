from common.schemas.credentials import CredentialResolved
from fastapi import HTTPException, Request, status


async def current_credential(request: Request) -> CredentialResolved:
    result = getattr(request.state, "identity", None)
    if result is None:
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
    return result
