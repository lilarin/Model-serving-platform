import logging
from collections.abc import AsyncGenerator, Mapping
from contextlib import asynccontextmanager

import httpx
from common.middlewares.rate_limit import install_rate_limit
from common.middlewares.metrics import install_metrics
from fastapi import FastAPI, Request, Response, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.config import get_settings
from app.routers.v1.router import router
from app.runtime import open_runtime

settings = get_settings()
logger = logging.getLogger("uvicorn.error")


@asynccontextmanager
async def lifespan(application: FastAPI) -> AsyncGenerator[None, None]:
    async with open_runtime(settings) as runtime:
        application.state.runtime = runtime
        yield


app = FastAPI(
    title="Platform Serving",
    version="1.0.0",
    debug=settings.debug,
    lifespan=lifespan,
    docs_url="/docs" if settings.debug else None,
    redoc_url="/redoc" if settings.debug else None,
    openapi_url="/openapi.json" if settings.debug else None,
)


def openai_error(
    message: str, error_type: str, code: str | None = None
) -> dict[str, object]:
    return {
        "error": {
            "message": message,
            "type": error_type,
            "param": None,
            "code": code,
        }
    }


def openai_rate_limit_response(
    status_code: int,
    message: str,
    headers: Mapping[str, str] | None = None,
) -> JSONResponse:
    error_type = (
        "rate_limit_error"
        if status_code == status.HTTP_429_TOO_MANY_REQUESTS
        else "server_error"
    )
    return JSONResponse(
        openai_error(message, error_type), status_code=status_code, headers=headers
    )


@app.exception_handler(StarletteHTTPException)
async def http_exception_handler(
    request: Request, error: StarletteHTTPException
) -> JSONResponse:
    error_type = {
        status.HTTP_401_UNAUTHORIZED: "authentication_error",
        status.HTTP_403_FORBIDDEN: "permission_error",
        status.HTTP_404_NOT_FOUND: "not_found_error",
        status.HTTP_429_TOO_MANY_REQUESTS: "rate_limit_error",
    }.get(
        error.status_code,
        "server_error"
        if error.status_code >= status.HTTP_500_INTERNAL_SERVER_ERROR
        else "invalid_request_error",
    )
    return JSONResponse(
        openai_error(str(error.detail), error_type),
        status_code=error.status_code,
        headers=error.headers,
    )


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(
    request: Request, error: RequestValidationError
) -> JSONResponse:
    return JSONResponse(
        openai_error("Request validation failed", "invalid_request_error"),
        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
    )


@app.exception_handler(Exception)
async def unhandled_exception_handler(
    request: Request, error: Exception
) -> JSONResponse:
    logger.error(
        "Unhandled public API error",
        exc_info=(type(error), error, error.__traceback__),
    )
    return JSONResponse(
        openai_error("Internal server error", "server_error"),
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
    )


@app.exception_handler(httpx.HTTPError)
async def upstream_error_handler(
    request: Request, error: httpx.HTTPError
) -> JSONResponse:
    logger.warning("Serving dependency request failed: %s", error)
    return JSONResponse(
        openai_error("upstream service unavailable", "server_error"),
        status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
    )


install_rate_limit(app, openai_rate_limit_response)
install_metrics(app)


app.include_router(router)


@app.get("/", tags=["Health"])
async def root() -> Response:
    return Response(status_code=status.HTTP_200_OK)
