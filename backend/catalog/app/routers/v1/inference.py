from typing import Annotated
from uuid import UUID

from common.middlewares.response_wrapper import wrap_response
from common.schemas.responses import UniformResponseSchema
from common.schemas.runtime import (
    DeploymentInferenceContext,
    DeploymentInferenceSnapshot,
)
from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.dependencies.catalog import catalog_service
from src.exceptions.catalog import (
    CatalogDeploymentAmbiguous,
    CatalogDeploymentNotFound,
)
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


@router.get(
    "/inference-context",
    response_model=UniformResponseSchema[DeploymentInferenceContext],
)
@wrap_response
async def inference_context(
    deployment_name: Annotated[str, Query()],
    tenant_id: Annotated[UUID, Query()],
    service: Annotated[CatalogService, Depends(catalog_service)],
) -> DeploymentInferenceContext:
    try:
        return await service.inference_context(tenant_id, deployment_name)
    except CatalogDeploymentNotFound as error:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="deployment not found"
        ) from error
    except CatalogDeploymentAmbiguous as error:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail="deployment name is ambiguous"
        ) from error
