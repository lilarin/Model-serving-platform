from fastapi import APIRouter, Depends, HTTPException, status

from app.dependencies.services import identity_service
from app.schemas.identity import AuthResponse, LoginRequest, RegisterRequest
from src.dataclasses.identity import Identity
from src.services.identity import IdentityService

router = APIRouter()


def _auth_response(token: str, identity: Identity) -> AuthResponse:
    return AuthResponse(
        access_token=token, role=identity.role.value, tenant_id=identity.tenant_id
    )


@router.post(
    "/register", response_model=AuthResponse, status_code=status.HTTP_201_CREATED
)
async def register(
    payload: RegisterRequest, service: IdentityService = Depends(identity_service)
) -> AuthResponse:
    try:
        token, identity = await service.register(payload.email, payload.password)
    except FileExistsError as error:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail="email already registered"
        ) from error
    return _auth_response(token, identity)


@router.post("/login", response_model=AuthResponse)
async def login(
    payload: LoginRequest, service: IdentityService = Depends(identity_service)
) -> AuthResponse:
    try:
        token, identity = await service.login(payload.email, payload.password)
    except LookupError as error:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="invalid credentials"
        ) from error
    return _auth_response(token, identity)
