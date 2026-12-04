import json
from collections.abc import AsyncIterator
from typing import Annotated
from uuid import UUID, uuid4

import httpx
from common.schemas.credentials import CredentialResolved
from common.schemas.inference import (
    TaskStreamCompleted,
    TaskStreamDelta,
    TaskStreamFailed,
)
from fastapi import APIRouter, Depends, Header, HTTPException, Request, status
from fastapi.responses import StreamingResponse

from app.dependencies.auth import current_credential
from src.schemas.openai import (
    ChatCompletionChoice,
    ChatCompletionMessage,
    ChatCompletionRequest,
    ChatCompletionResponse,
    ChatCompletionUsage,
    OpenAIModel,
    OpenAIModelList,
)
from src.services.serving import ServingService

router = APIRouter()


def serving_service(request: Request) -> ServingService:
    return ServingService(request.app.state.runtime)


@router.get("/models", response_model=OpenAIModelList)
async def list_models(
    service: Annotated[ServingService, Depends(serving_service)],
    credential: Annotated[CredentialResolved, Depends(current_credential)],
) -> OpenAIModelList:
    try:
        deployments = await service.available_deployments(credential.tenant_id)
    except (httpx.HTTPError, ValueError) as error:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="model catalog unavailable",
        ) from error
    return OpenAIModelList(
        data=[
            OpenAIModel(
                id=deployment.name,
                owned_by="platform",
                capabilities=deployment.capabilities,
            )
            for deployment in deployments
        ]
    )


@router.post("/chat/completions", response_model=ChatCompletionResponse)
async def chat_completions(
    body: ChatCompletionRequest,
    service: Annotated[ServingService, Depends(serving_service)],
    credential: Annotated[CredentialResolved, Depends(current_credential)],
    idempotency_key: Annotated[str | None, Header(alias="Idempotency-Key")] = None,
) -> ChatCompletionResponse | StreamingResponse:
    key = str(uuid4()) if idempotency_key is None else idempotency_key
    if not key or len(key) > 255:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail="invalid Idempotency-Key"
        )
    try:
        matches = await service.find_deployment(credential.tenant_id, body.model)
        if not matches:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="model not found"
            )
        if len(matches) > 1:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT, detail="model name is ambiguous"
            )
        deployment = matches[0]
        if body.temperature and not deployment.capabilities.temperature:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="temperature is not supported by this deployment",
            )
        if body.stream and not deployment.capabilities.streaming:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="streaming is not supported by this deployment",
            )
        accepted = await service.create_task(
            tenant_id=credential.tenant_id,
            deployment_id=deployment.deployment_id,
            messages=body.messages,
            max_completion_tokens=body.max_completion_tokens,
            temperature=body.temperature,
            idempotency_key=key,
            stream=body.stream,
        )
    except HTTPException:
        raise
    except httpx.HTTPStatusError as error:
        raise _upstream_error(error) from error
    except (httpx.HTTPError, ValueError) as error:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="upstream service unavailable",
        ) from error

    completion_id = f"chatcmpl-{uuid4().hex}"
    created = int(accepted.accepted_at.timestamp())
    if body.stream:
        return StreamingResponse(
            stream_completion(
                service,
                accepted.task_id,
                credential.tenant_id,
                body.model,
                completion_id,
                created,
            ),
            media_type="text/event-stream",
            headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
        )

    try:
        result = await service.result(accepted.task_id, credential.tenant_id)
    except httpx.HTTPStatusError as error:
        raise _upstream_error(error) from error
    except (httpx.HTTPError, ValueError) as error:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="inference service unavailable",
        ) from error
    return ChatCompletionResponse(
        id=completion_id,
        created=int(result.completed_at.timestamp()),
        model=body.model,
        choices=[
            ChatCompletionChoice(message=ChatCompletionMessage(content=result.output))
        ],
        usage=ChatCompletionUsage(
            prompt_tokens=result.input_tokens,
            completion_tokens=result.output_tokens,
            total_tokens=result.input_tokens + result.output_tokens,
        ),
    )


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


async def stream_completion(
    service: ServingService,
    task_id: UUID,
    tenant_id: UUID,
    model: str,
    completion_id: str,
    created: int,
) -> AsyncIterator[str]:
    try:
        yield _sse(_chunk(completion_id, created, model, {"role": "assistant"}, None))
        async for record in service.stream_events(task_id, tenant_id):
            if isinstance(record.event, TaskStreamDelta):
                yield _sse(
                    _chunk(
                        completion_id,
                        created,
                        model,
                        {"content": record.event.content},
                        None,
                    )
                )
            elif isinstance(record.event, TaskStreamCompleted):
                usage = {
                    "prompt_tokens": record.event.input_tokens,
                    "completion_tokens": record.event.output_tokens,
                    "total_tokens": record.event.input_tokens
                    + record.event.output_tokens,
                }
                yield _sse(_chunk(completion_id, created, model, {}, "stop", usage))
                yield _sse("[DONE]")
                return
            elif isinstance(record.event, TaskStreamFailed):
                yield _sse(
                    _openai_stream_error(record.event.code, record.event.message)
                )
                yield _sse("[DONE]")
                return
        yield _sse(
            _openai_stream_error("server_error", "Inference stream ended unexpectedly")
        )
        yield _sse("[DONE]")
    except Exception:
        yield _sse(
            _openai_stream_error("server_error", "Inference service unavailable")
        )
        yield _sse("[DONE]")


def _chunk(
    completion_id: str,
    created: int,
    model: str,
    delta: dict[str, str],
    finish_reason: str | None,
    usage: dict[str, int] | None = None,
) -> dict[str, object]:
    chunk: dict[str, object] = {
        "id": completion_id,
        "object": "chat.completion.chunk",
        "created": created,
        "model": model,
        "choices": [{"index": 0, "delta": delta, "finish_reason": finish_reason}],
    }
    if usage is not None:
        chunk["usage"] = usage
    return chunk


def _openai_stream_error(code: str, message: str) -> dict[str, object]:
    return {
        "error": {
            "message": message,
            "type": "server_error",
            "param": None,
            "code": code,
        }
    }


def _sse(payload: object) -> str:
    return f"data: {json.dumps(payload, separators=(',', ':'))}\n\n"
