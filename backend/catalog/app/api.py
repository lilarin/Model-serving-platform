import asyncio
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

from common.middlewares.error_handlers import install_error_handlers
from common.middlewares.metrics import install_metrics
from fastapi import FastAPI, Response, status
from fastapi.middleware.cors import CORSMiddleware

from app.config import get_settings
from app.routers.v1.router import router
from app.runtime import open_runtime

settings = get_settings()


@asynccontextmanager
async def lifespan(application: FastAPI) -> AsyncGenerator[None, None]:
    async with open_runtime(settings) as runtime:
        application.state.runtime = runtime
        async with asyncio.TaskGroup() as task_group:
            reconciliation = task_group.create_task(
                runtime.model_runtime_controller.reconcile_loop()
            )
            try:
                yield
            finally:
                reconciliation.cancel()


app = FastAPI(
    title="Platform Catalog",
    version="1.0.0",
    debug=False,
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


app = CORSMiddleware(
    app=app,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
