from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

from common.middlewares.error_handlers import install_error_handlers
from common.middlewares.metrics import install_metrics
from fastapi import FastAPI, Response, status
from fastapi.middleware.cors import CORSMiddleware

from app.config import get_settings
from app.routers.v1.router import router
from app.runtime import open_runtime
from src.tasks.worker import consume_requests

settings = get_settings()


@asynccontextmanager
async def lifespan(application: FastAPI) -> AsyncGenerator[None, None]:
    async with open_runtime(settings) as runtime:
        application.state.runtime = runtime
        async with consume_requests(
            runtime.rabbitmq,
            runtime.model_runtime,
            runtime.billing,
            runtime.settings.inference_retry_delay_seconds,
            runtime.settings.inference_max_attempts,
        ):
            yield


app = FastAPI(
    title="Platform Inference",
    version="1.0.0",
    debug=settings.debug,
    lifespan=lifespan,
    docs_url="/docs" if settings.debug else None,
    redoc_url="/redoc" if settings.debug else None,
    openapi_url="/openapi.json" if settings.debug else None,
)
install_error_handlers(app)
install_metrics(app)

app.include_router(router, prefix="/api")


@app.get("/", tags=["Health"])
async def root() -> Response:
    return Response(status_code=status.HTTP_200_OK)


app = CORSMiddleware(
    app=app,
    allow_origins=["*"] if settings.debug else [],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)
