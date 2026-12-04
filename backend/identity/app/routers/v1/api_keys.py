from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Response, status

from app.dependencies.auth import IdentityDependency
from app.dependencies.services import api_key_service
from app.schemas.api_keys import ApiKeyCreated, ApiKeyView, CreateApiKeyRequest
from src.dataclasses.identity import CreatedApiKey
from src.services.api_keys import ApiKeyService

router = APIRouter()


@router.post("", response_model=ApiKeyCreated, status_code=status.HTTP_201_CREATED)
async def create_key(
    payload: CreateApiKeyRequest,
    identity: IdentityDependency,
    service: ApiKeyService = Depends(api_key_service),
) -> ApiKeyCreated:
    result: CreatedApiKey = await service.create(identity, payload.expires_in_days)
    return ApiKeyCreated(
        key_id=result.key_id,
        expires_at=result.expires_at,
        revoked_at=result.revoked_at,
        api_key=result.api_key,
    )


@router.get("", response_model=list[ApiKeyView])
async def list_keys(
    identity: IdentityDependency, service: ApiKeyService = Depends(api_key_service)
) -> list[ApiKeyView]:
    return [
        ApiKeyView(
            key_id=item.key_id,
            expires_at=item.expires_at,
            revoked_at=item.revoked_at,
        )
        for item in await service.list(identity)
    ]


@router.delete("/{key_id}", status_code=status.HTTP_204_NO_CONTENT)
async def revoke_key(
    key_id: UUID,
    identity: IdentityDependency,
    service: ApiKeyService = Depends(api_key_service),
) -> Response:
    try:
        await service.revoke(key_id, identity)
    except LookupError as error:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="api key not found"
        ) from error
    return Response(status_code=status.HTTP_204_NO_CONTENT)
