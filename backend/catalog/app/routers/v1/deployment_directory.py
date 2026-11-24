from typing import Annotated
from uuid import UUID

from common.middlewares.response_wrapper import wrap_response
from common.schemas.catalog import (
    AdminDeploymentDirectoryResponse,
    AdminDeploymentReference,
    DeploymentDirectoryResponse,
    DeploymentReference,
)
from common.schemas.responses import UniformResponseSchema
from fastapi import APIRouter, Depends

from app.dependencies.catalog import catalog_service
from src.dataclasses.deployment_directory import (
    DeploymentReference as CatalogDeployment,
)
from src.services.catalog import CatalogService

router = APIRouter()


def _deployment_reference(item: CatalogDeployment) -> DeploymentReference:
    return DeploymentReference(
        deployment_id=item.deployment_id,
        name=item.name,
        capabilities=item.capabilities,
    )


@router.get(
    "/public", response_model=UniformResponseSchema[DeploymentDirectoryResponse]
)
@wrap_response
async def public_deployment_directory(
    service: Annotated[CatalogService, Depends(catalog_service)],
) -> DeploymentDirectoryResponse:
    deployments = await service.public_deployment_directory()
    return DeploymentDirectoryResponse(
        schema_version="v1",
        deployments=[_deployment_reference(item) for item in deployments],
    )


@router.get(
    "/tenants/{tenant_id}",
    response_model=UniformResponseSchema[DeploymentDirectoryResponse],
)
@wrap_response
async def tenant_deployment_directory(
    tenant_id: UUID,
    service: Annotated[CatalogService, Depends(catalog_service)],
) -> DeploymentDirectoryResponse:
    deployments = await service.tenant_deployment_directory(tenant_id)
    return DeploymentDirectoryResponse(
        schema_version="v1",
        deployments=[_deployment_reference(item) for item in deployments],
    )


@router.get(
    "/admin", response_model=UniformResponseSchema[AdminDeploymentDirectoryResponse]
)
@wrap_response
async def admin_deployment_directory(
    service: Annotated[CatalogService, Depends(catalog_service)],
) -> AdminDeploymentDirectoryResponse:
    deployments = await service.admin_deployment_directory()
    return AdminDeploymentDirectoryResponse(
        schema_version="v1",
        deployments=[
            AdminDeploymentReference(
                schema_version="v1",
                deployment_id=item.deployment_id,
                name=item.name,
                is_public=item.is_public,
            )
            for item in deployments
        ],
    )
