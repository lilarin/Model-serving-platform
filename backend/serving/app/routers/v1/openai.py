from collections.abc import AsyncIterator
from typing import Annotated

import httpx
from fastapi import APIRouter, Header, HTTPException, Request, status
from fastapi.responses import Response, StreamingResponse

from src.schemas.openai import ChatCompletionRequest

router = APIRouter()


@router.get("/models")
async def list_models(
    request: Request, authorization: Annotated[str, Header()]
) -> Response:
    try:
        response = await request.app.state.runtime.inference.models(authorization)
        response.raise_for_status()
    except httpx.HTTPStatusError as error:
        raise _upstream_error(error) from error
    except httpx.HTTPError as error:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="upstream service unavailable",
        ) from error
    return Response(
        content=response.content,
        status_code=response.status_code,
        headers={"Content-Type": response.headers["content-type"]},
    )


@router.post("/chat/completions")
async def chat_completions(
    body: ChatCompletionRequest,
    request: Request,
    authorization: Annotated[str, Header()],
) -> Response:
    try:
        response = await request.app.state.runtime.inference.chat_completions(
            await request.body(), authorization, body.stream
        )
        response.raise_for_status()
    except httpx.HTTPStatusError as error:
        await error.response.aread()
        await error.response.aclose()
        raise _upstream_error(error) from error
    except httpx.HTTPError as error:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="inference service unavailable",
        ) from error

    headers = {
        name: value
        for name, value in response.headers.items()
        if name.lower() in {"content-type", "cache-control", "x-accel-buffering"}
    }
    if body.stream:
        return StreamingResponse(
            _stream_response(response),
            status_code=response.status_code,
            headers=headers,
        )
    content = response.content
    await response.aclose()
    return Response(content=content, status_code=response.status_code, headers=headers)


async def _stream_response(response: httpx.Response) -> AsyncIterator[bytes]:
    try:
        async for chunk in response.aiter_raw():
            yield chunk
    finally:
        await response.aclose()


def _upstream_error(error: httpx.HTTPStatusError) -> HTTPException:
    status_code = error.response.status_code
    if status_code in (
        status.HTTP_402_PAYMENT_REQUIRED,
        status.HTTP_404_NOT_FOUND,
        status.HTTP_409_CONFLICT,
        status.HTTP_422_UNPROCESSABLE_ENTITY,
        status.HTTP_429_TOO_MANY_REQUESTS,
    ):
        try:
            payload = error.response.json()
            detail = payload.get("error")
            message = (
                detail.get("message", "inference request failed")
                if isinstance(detail, dict)
                else detail or "inference request failed"
            )
        except (ValueError, AttributeError):
            message = "inference request failed"
        return HTTPException(status_code=status_code, detail=message)
    return HTTPException(
        status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        detail="upstream service unavailable",
    )
