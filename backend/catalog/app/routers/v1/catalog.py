from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status

from app.dataclasses.request_identity import RequestIdentity
from app.dependencies.catalog import catalog_service, request_identity
from app.schemas.deployment import DeploymentSummary
from app.schemas.model import ModelSummary, ModelVersionSummary
from app.schemas.pagination import Page
from src.services.catalog import CatalogService

router = APIRouter()


def _validate_limit(request: Request, limit: int) -> None:
    if limit > request.app.state.runtime.settings.max_page_size:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="limit exceeds configured maximum",
        )


@router.get("/deployments", response_model=Page[DeploymentSummary])
async def deployments(
    request: Request,
    identity: Annotated[RequestIdentity, Depends(request_identity)],
    page: Annotated[int, Query(gt=0)],
    limit: Annotated[int, Query(gt=0)],
    service: Annotated[CatalogService, Depends(catalog_service)],
) -> Page[DeploymentSummary]:
    _validate_limit(request, limit)
    items, total = await service.list_deployments(identity.tenant_id, page, limit)
    return Page(
        items=[
            DeploymentSummary.model_validate(item, from_attributes=True)
            for item in items
        ],
        page=page,
        limit=limit,
        total=total,
    )


@router.get("/models", response_model=Page[ModelSummary])
async def models(
    request: Request,
    identity: Annotated[RequestIdentity, Depends(request_identity)],
    page: Annotated[int, Query(gt=0)],
    limit: Annotated[int, Query(gt=0)],
    service: Annotated[CatalogService, Depends(catalog_service)],
) -> Page[ModelSummary]:
    _validate_limit(request, limit)
    items, total = await service.list_models(identity.tenant_id, page, limit)
    return Page(
        items=[
            ModelSummary.model_validate(item, from_attributes=True) for item in items
        ],
        page=page,
        limit=limit,
        total=total,
    )


@router.get("/models/{model_id}/versions", response_model=Page[ModelVersionSummary])
async def model_versions(
    model_id: UUID,
    request: Request,
    identity: Annotated[RequestIdentity, Depends(request_identity)],
    page: Annotated[int, Query(gt=0)],
    limit: Annotated[int, Query(gt=0)],
    service: Annotated[CatalogService, Depends(catalog_service)],
) -> Page[ModelVersionSummary]:
    _validate_limit(request, limit)
    items, total = await service.list_versions(
        identity.tenant_id, model_id, page, limit
    )
    return Page(
        items=[
            ModelVersionSummary.model_validate(item, from_attributes=True)
            for item in items
        ],
        page=page,
        limit=limit,
        total=total,
    )
