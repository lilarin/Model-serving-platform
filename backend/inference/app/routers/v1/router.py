from fastapi import APIRouter

from app.routers.v1 import documentation, inference, openai

router = APIRouter(prefix="/v1")
router.include_router(inference.router, prefix="/tasks", tags=["Tasks"])
router.include_router(openai.router, tags=["OpenAI"])
router.include_router(documentation.router, tags=["Documentation"])
