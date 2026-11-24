from fastapi import APIRouter, Depends

from app.dependencies.catalog import authorize_service_request, require_admin
from app.routers.v1 import (
    admin_deployments,
    admin_runtime,
    catalog,
    deployment_directory,
    inference,
    public_deployments,
    runtime,
)

router = APIRouter(prefix="/v1")
router.include_router(catalog.router, tags=["Catalog"])
router.include_router(
    admin_deployments.router,
    prefix="/admin",
    dependencies=[Depends(require_admin)],
    tags=["Catalog administration"],
)
router.include_router(
    admin_runtime.router,
    prefix="/admin",
    dependencies=[Depends(require_admin)],
    tags=["Catalog administration"],
)
router.include_router(
    inference.router,
    prefix="/deployments",
    dependencies=[Depends(authorize_service_request)],
    tags=["Catalog service"],
)
router.include_router(
    public_deployments.router,
    prefix="/deployments/public",
    dependencies=[Depends(authorize_service_request)],
    tags=["Catalog service"],
)
router.include_router(
    deployment_directory.router,
    prefix="/deployments/directory",
    dependencies=[Depends(authorize_service_request)],
    tags=["Catalog service"],
)
router.include_router(
    runtime.router,
    prefix="/runtime",
    dependencies=[Depends(authorize_service_request)],
    tags=["Runtime"],
)
