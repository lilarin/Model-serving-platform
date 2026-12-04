from fastapi import APIRouter, Depends

from app.dependencies.identity import admin_identity, current_identity
from app.routers.v1 import (
    admin_billing,
    public_pricing,
    service_billing,
    usage,
    workspace_billing,
)
from app.runtime import authorize_service_request

router = APIRouter(prefix="/v1")
router.include_router(public_pricing.router, tags=["pricing"])
router.include_router(
    workspace_billing.router,
    prefix="/billing",
    dependencies=[Depends(current_identity)],
    tags=["billing"],
)
router.include_router(
    usage.router,
    prefix="/billing/usage",
    dependencies=[Depends(current_identity)],
    tags=["billing usage"],
)
router.include_router(
    admin_billing.router,
    prefix="/admin",
    dependencies=[Depends(admin_identity)],
    tags=["admin billing"],
)
router.include_router(
    service_billing.router,
    prefix="/billing",
    dependencies=[Depends(authorize_service_request)],
    tags=["billing service"],
)
