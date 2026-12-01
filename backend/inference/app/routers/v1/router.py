from fastapi import APIRouter, Depends

from app.dependencies.service_auth import authorize_service_request
from app.routers import inference_tasks
from app.routers.v1 import audit, documentation, inference, usage

router = APIRouter(prefix="/v1")
router.include_router(inference.router, prefix="/tasks", tags=["Tasks"])
router.include_router(audit.router, tags=["Audit"])
router.include_router(usage.router, prefix="/usage", tags=["Usage"])
router.include_router(documentation.router, tags=["Documentation"])
router.include_router(
    inference_tasks.router,
    prefix="/inference",
    dependencies=[Depends(authorize_service_request)],
    tags=["Inference service"],
)
