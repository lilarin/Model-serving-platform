import asyncio
from collections.abc import AsyncGenerator
from contextlib import aclosing
from typing import Annotated, Any

import httpx
from common.schemas.credentials import CredentialResolved
from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.responses import StreamingResponse
from starlette.types import Receive, Scope, Send

from app.dependencies.auth import current_credential
from app.runtime import Runtime
from src.schemas.openai import (
    ChatCompletionRequest,
    ChatCompletionResponse,
    OpenAIModel,
    OpenAIModelList,
)

router = APIRouter()


class _ClosingStreamingResponse(StreamingResponse):
    def __init__(self, content: AsyncGenerator[str, None], **kwargs: Any) -> None:
        self._content = content
        super().__init__(content, **kwargs)

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        async with aclosing(self._content):
            await super().__call__(scope, receive, send)


@router.get("/models", response_model=OpenAIModelList)
async def list_models(
    request: Request,
    identity: Annotated[CredentialResolved, Depends(current_credential)],
) -> OpenAIModelList:
    runtime: Runtime = request.app.state.runtime
    try:
        deployments, rates = await asyncio.gather(
            runtime.catalog.deployments(identity.tenant_id), runtime.billing.rates()
        )
    except (httpx.HTTPError, ValueError) as error:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="model catalog or billing service unavailable",
        ) from error
    priced_deployments = {rate.deployment_id for rate in rates}
    return OpenAIModelList(
        data=[
            OpenAIModel(
                id=deployment.name,
                owned_by="platform",
                capabilities=deployment.capabilities,
            )
            for deployment in deployments
            if deployment.deployment_id in priced_deployments
        ]
    )


@router.post("/chat/completions", response_model=ChatCompletionResponse)
async def chat_completions(
    body: ChatCompletionRequest,
    request: Request,
    identity: Annotated[CredentialResolved, Depends(current_credential)],
) -> ChatCompletionResponse | StreamingResponse:
    runtime: Runtime = request.app.state.runtime
    result = await runtime.chat_completion.complete(identity.tenant_id, body)
    if not isinstance(result, ChatCompletionResponse):
        return _ClosingStreamingResponse(
            result,
            media_type="text/event-stream",
            headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
        )
    return result
