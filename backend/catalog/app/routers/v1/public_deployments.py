from typing import Annotated

from common.middlewares.response_wrapper import wrap_response
from common.schemas.responses import UniformResponseSchema
from fastapi import APIRouter, Depends, Query

from app.dependencies.catalog import catalog_service
from app.schemas.deployment import DeploymentSummary
from app.schemas.pagination import Page
from src.services.catalog import CatalogService

router = APIRouter()


@router.get("", response_model=UniformResponseSchema[Page[DeploymentSummary]])
@wrap_response
async def public_deployments(
    page: Annotated[int, Query(gt=0)],
    limit: Annotated[int, Query(gt=0)],
    service: Annotated[CatalogService, Depends(catalog_service)],
) -> Page[DeploymentSummary]:
    items, total = await service.list_public_deployments(page, limit)
    return Page(
        items=[
            DeploymentSummary.model_validate(item, from_attributes=True)
            for item in items
        ],
        page=page,
        limit=limit,
        total=total,
    )
