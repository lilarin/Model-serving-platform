from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

from common.middlewares.cache import install_cache
from common.middlewares.error_handlers import install_error_handlers
from common.middlewares.metrics import install_metrics
from fastapi import FastAPI, Response, status

from app.config import get_settings
from app.routers.v1.router import router
from app.runtime import open_runtime

settings = get_settings()


@asynccontextmanager
async def lifespan(application: FastAPI) -> AsyncGenerator[None, None]:
    async with open_runtime(settings) as runtime:
        install_cache(runtime.redis, settings.cache_ttl_seconds)
        application.state.runtime = runtime
        yield


app = FastAPI(
    title="Platform Billing",
    version="1.0.0",
    debug=settings.debug,
    docs_url="/docs" if settings.debug else None,
    redoc_url="/redoc" if settings.debug else None,
    openapi_url="/openapi.json" if settings.debug else None,
    lifespan=lifespan,
)
install_error_handlers(app)
install_metrics(app)

app.include_router(router, prefix="/api")


@app.get("/", tags=["Health"])
async def root() -> Response:
    return Response(status_code=status.HTTP_200_OK)
