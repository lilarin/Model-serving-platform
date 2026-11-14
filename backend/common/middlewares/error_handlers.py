import logging
from collections.abc import Mapping

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from common.schemas.responses import UniformResponseSchema

logger = logging.getLogger("uvicorn.error")


def _error_response(
    status_code: int,
    error: str,
    headers: Mapping[str, str] | None = None,
) -> JSONResponse:
    body = UniformResponseSchema[None](success=False, data=None, error=error)
    return JSONResponse(
        content=body.model_dump(mode="json"),
        status_code=status_code,
        headers=headers,
    )


def install_error_handlers(application: FastAPI) -> None:
    @application.exception_handler(StarletteHTTPException)
    async def http_error(
        request: Request, error: StarletteHTTPException
    ) -> JSONResponse:
        return _error_response(error.status_code, str(error.detail), error.headers)

    @application.exception_handler(RequestValidationError)
    async def validation_error(
        request: Request, error: RequestValidationError
    ) -> JSONResponse:
        return _error_response(422, "Request validation failed")

    @application.exception_handler(Exception)
    async def unhandled_error(request: Request, error: Exception) -> JSONResponse:
        logger.error(
            "Unhandled service error",
            exc_info=(type(error), error, error.__traceback__),
        )
        return _error_response(500, "Internal server error")
