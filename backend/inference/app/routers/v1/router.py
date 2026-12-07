from fastapi import APIRouter

from app.routers.v1 import documentation, inference

router = APIRouter(prefix="/v1")
router.include_router(inference.router, prefix="/tasks", tags=["Tasks"])
router.include_router(documentation.router, tags=["Documentation"])
