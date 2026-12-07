from typing import Annotated

from fastapi import APIRouter, Depends

from app.dependencies.catalog import catalog_service
from app.schemas.deployment import AdminDeploymentOption
from src.services.catalog import CatalogService

router = APIRouter()


@router.get("/deployments", response_model=list[AdminDeploymentOption])
async def admin_deployments(
    service: Annotated[CatalogService, Depends(catalog_service)],
) -> list[AdminDeploymentOption]:
    deployments = await service.admin_deployment_directory()
    return [
        AdminDeploymentOption.model_validate(item, from_attributes=True)
        for item in deployments
    ]
