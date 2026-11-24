from typing import Annotated
from uuid import UUID

from common.middlewares.response_wrapper import wrap_response
from common.schemas.responses import UniformResponseSchema
from common.schemas.runtime import DeploymentInferenceSnapshot
from fastapi import APIRouter, Depends, Query

from app.dependencies.catalog import catalog_service
from src.services.catalog import CatalogService

router = APIRouter()


@router.get(
    "/{deployment_id}/inference-snapshot",
    response_model=UniformResponseSchema[DeploymentInferenceSnapshot],
)
@wrap_response
async def inference_snapshot(
    deployment_id: UUID,
    tenant_id: Annotated[UUID, Query()],
    service: Annotated[CatalogService, Depends(catalog_service)],
) -> DeploymentInferenceSnapshot:
    return await service.inference_snapshot(tenant_id, deployment_id)
