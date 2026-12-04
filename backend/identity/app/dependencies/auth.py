from typing import Annotated

from common.schemas.credentials import CredentialResolved
from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jwt.exceptions import PyJWTError

from app.dependencies.services import credential_service
from src.dataclasses.identity import Identity
from src.enums.identity import Role
from src.services.credential_resolution import CredentialResolutionService
from src.services.jwt_tokens import decode_access_token

bearer = HTTPBearer(auto_error=False)


async def current_identity(
    request: Request,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
    service: Annotated[CredentialResolutionService, Depends(credential_service)],
) -> Identity:
    if credentials is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="unauthenticated",
            headers={"WWW-Authenticate": "Bearer"},
        )
    try:
        return decode_access_token(
            credentials.credentials, request.app.state.settings.jwt_secret
        )
    except (PyJWTError, KeyError, ValueError):
        result = await service.resolve(credentials.credentials)
        if isinstance(result, CredentialResolved):
            return Identity(
                user_id=result.account_id,
                tenant_id=result.tenant_id,
                role=Role(result.role.value),
            )
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="unauthenticated",
            headers={"WWW-Authenticate": "Bearer"},
        )


IdentityDependency = Annotated[Identity, Depends(current_identity)]


async def admin_identity(identity: IdentityDependency) -> Identity:
    if identity.role is not Role.ADMIN:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, detail="admin access required"
        )
    return identity
