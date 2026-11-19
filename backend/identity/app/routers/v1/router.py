from fastapi import APIRouter, Depends

from app.dependencies.auth import admin_identity, current_identity
from app.routers.v1 import admin, api_keys, auth, service_identity
from app.routers.v1.service_identity import authorize_service_request

router = APIRouter(prefix="/v1")
router.include_router(auth.router, prefix="/auth", tags=["auth"])
router.include_router(
    api_keys.router,
    prefix="/api-keys",
    dependencies=[Depends(current_identity)],
    tags=["api keys"],
)
router.include_router(
    admin.router,
    prefix="/admin",
    dependencies=[Depends(admin_identity)],
    tags=["admin"],
)
router.include_router(
    service_identity.router,
    dependencies=[Depends(authorize_service_request)],
    tags=["identity service"],
)
