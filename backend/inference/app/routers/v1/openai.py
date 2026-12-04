import asyncio
import json
from collections.abc import AsyncIterator
from typing import Annotated
from uuid import UUID, uuid4

import httpx
from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.responses import StreamingResponse

from app.dependencies.services import inference_service, tenant_id
from app.runtime import InferenceRuntime
from app.schemas.openai import (
    ChatCompletionChoice,
    ChatCompletionMessage,
    ChatCompletionRequest,
    ChatCompletionResponse,
    ChatCompletionUsage,
    OpenAIModel,
    OpenAIModelList,
)
from src.enums.task_state import TaskState
from src.schemas.streaming import (
    StreamCompleted,
    StreamDelta,
)
from src.schemas.tasks import ChatInput, GenerationParameters, NoAdapter
from src.services.inference import (
    InferenceService,
    RuntimeUnavailable,
    TaskIdempotencyConflict,
    TaskValidationError,
)

router = APIRouter()


@router.get("/models")
async def list_models(
    request: Request,
    tenant: Annotated[UUID, Depends(tenant_id)],
) -> OpenAIModelList:
    try:
        runtime: InferenceRuntime = request.app.state.runtime
        directory, rates = await asyncio.gather(
            runtime.catalog.deployment_directory(tenant), runtime.billing.rates()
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
            for deployment in directory.deployments
            if deployment.deployment_id in priced_deployments
        ]
    )


@router.post(
    "/chat/completions",
    response_model=ChatCompletionResponse,
    openapi_extra={
        "requestBody": {
            "content": {
                "application/json": {
                    "example": {
                        "model": "REPLACE_WITH_MODEL_ID_FROM_GET_V1_MODELS",
                        "messages": [
                            {"role": "user", "content": "Hello, how are you?"}
                        ],
                        "max_completion_tokens": 128,
                        "temperature": 0.2,
                    }
                }
            }
        }
    },
    responses={
        status.HTTP_200_OK: {
            "content": {"text/event-stream": {"schema": {"type": "string"}}}
        }
    },
)
async def chat_completions(
    body: ChatCompletionRequest,
    request: Request,
    service: Annotated[InferenceService, Depends(inference_service)],
    tenant: Annotated[UUID, Depends(tenant_id)],
) -> ChatCompletionResponse | StreamingResponse:
    try:
        directory = await request.app.state.runtime.catalog.deployment_directory(tenant)
    except (httpx.HTTPError, ValueError) as error:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="catalog service unavailable",
        ) from error
    matching_deployments = [
        deployment
        for deployment in directory.deployments
        if deployment.name == body.model
    ]
    if not matching_deployments:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="model not found"
        )
    if len(matching_deployments) > 1:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail="model name is ambiguous"
        )
    deployment = matching_deployments[0]
    if body.temperature and not deployment.capabilities.temperature:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="temperature is not supported by this deployment",
        )
    deployment_id = deployment.deployment_id

    idempotency_key = request.headers.get("Idempotency-Key")
    if idempotency_key is None:
        idempotency_key = str(uuid4())
    elif not idempotency_key or len(idempotency_key) > 255:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail="invalid Idempotency-Key"
        )

    task_id = uuid4()
    try:
        accepted = await service.create(
            tenant,
            deployment_id,
            ChatInput(kind="chat", messages=body.messages, stream=body.stream),
            GenerationParameters(
                max_output_tokens=body.max_completion_tokens,
                temperature=body.temperature,
            ),
            NoAdapter(kind="none"),
            idempotency_key,
            task_id,
        )
    except TaskValidationError as error:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(error)
        ) from error
    except RuntimeUnavailable as error:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(error)
        ) from error
    except TaskIdempotencyConflict as error:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail=str(error)
        ) from error
    except httpx.HTTPStatusError as error:
        if error.response.status_code == status.HTTP_404_NOT_FOUND:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="model not found"
            ) from error
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="catalog service unavailable",
        ) from error
    except httpx.HTTPError as error:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="catalog service unavailable",
        ) from error
    except ValueError as error:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="catalog or tokenizer response was invalid",
        ) from error

    chat_id = f"chatcmpl-{uuid4().hex}"
    created = int(accepted.accepted_at.timestamp())
    if body.stream:
        return StreamingResponse(
            stream_completion(
                request,
                service,
                accepted.task_id,
                tenant,
                body.model,
                chat_id,
                created,
            ),
            media_type="text/event-stream",
            headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
        )

    return await await_completion(
        request, service, accepted.task_id, tenant, body.model, chat_id
    )


async def await_completion(
    request: Request,
    service: InferenceService,
    task_id: UUID,
    tenant_id: UUID,
    model: str,
    chat_id: str,
) -> ChatCompletionResponse:
    runtime = request.app.state.runtime
    pubsub = await runtime.stream_notifier.subscribe(task_id)
    try:
        while True:
            status = await service.get(task_id, tenant_id)
            if status.state == TaskState.SUCCEEDED:
                return ChatCompletionResponse(
                    id=chat_id,
                    created=int(status.completed_at.timestamp()),
                    model=model,
                    choices=[
                        ChatCompletionChoice(
                            message=ChatCompletionMessage(content=status.output)
                        )
                    ],
                    usage=ChatCompletionUsage(
                        prompt_tokens=status.input_tokens,
                        completion_tokens=status.output_tokens,
                        total_tokens=status.input_tokens + status.output_tokens,
                    ),
                )
            if status.state == TaskState.FAILED:
                raise _task_failure(status.code, status.message)
            await pubsub.get_message(
                ignore_subscribe_messages=True,
                timeout=runtime.settings.stream_heartbeat_seconds,
            )
    finally:
        await pubsub.aclose()


async def stream_completion(
    request: Request,
    service: InferenceService,
    task_id: UUID,
    tenant_id: UUID,
    model: str,
    chat_id: str,
    created: int,
) -> AsyncIterator[str]:
    runtime = request.app.state.runtime
    pubsub = await runtime.stream_notifier.subscribe(task_id)
    sequence = -1
    try:
        yield _sse(
            _chunk(
                chat_id,
                created,
                model,
                {"role": "assistant"},
                None,
            )
        )
        while True:
            events = await service.stream_events(
                task_id, tenant_id, sequence, runtime.settings.max_page_size
            )
            for record in events:
                sequence = record.sequence
                if isinstance(record.event, StreamDelta):
                    yield _sse(
                        _chunk(
                            chat_id,
                            created,
                            model,
                            {"content": record.event.content},
                            None,
                        )
                    )
                elif isinstance(record.event, StreamCompleted):
                    yield _sse(
                        _chunk(
                            chat_id,
                            created,
                            model,
                            {},
                            "stop",
                            {
                                "prompt_tokens": record.event.input_tokens,
                                "completion_tokens": record.event.output_tokens,
                                "total_tokens": (
                                    record.event.input_tokens
                                    + record.event.output_tokens
                                ),
                            },
                        )
                    )
                    yield _sse("[DONE]")
                    return
                else:
                    yield _sse(
                        {
                            "error": {
                                "message": record.event.message,
                                "type": "server_error",
                                "param": None,
                                "code": record.event.code,
                            }
                        }
                    )
                    yield _sse("[DONE]")
                    return

            if len(events) == runtime.settings.max_page_size:
                continue

            status = await service.get(task_id, tenant_id)
            if status.state == TaskState.FAILED:
                yield _sse(
                    {
                        "error": {
                            "message": status.message,
                            "type": "server_error",
                            "param": None,
                            "code": status.code,
                        }
                    }
                )
                yield _sse("[DONE]")
                return
            message = await pubsub.get_message(
                ignore_subscribe_messages=True,
                timeout=runtime.settings.stream_heartbeat_seconds,
            )
            if message is None:
                yield ": keep-alive\n\n"
    finally:
        await pubsub.aclose()


def _chunk(
    chat_id: str,
    created: int,
    model: str,
    delta: dict[str, str],
    finish_reason: str | None,
    usage: dict[str, int] | None = None,
) -> dict[str, object]:
    chunk: dict[str, object] = {
        "id": chat_id,
        "object": "chat.completion.chunk",
        "created": created,
        "model": model,
        "choices": [{"index": 0, "delta": delta, "finish_reason": finish_reason}],
    }
    if usage is not None:
        chunk["usage"] = usage
    return chunk


def _sse(payload: object) -> str:
    return f"data: {json.dumps(payload, separators=(',', ':'))}\n\n"


def _task_failure(code: str, message: str) -> HTTPException:
    if code == "insufficient_balance":
        return HTTPException(
            status_code=status.HTTP_402_PAYMENT_REQUIRED, detail=message
        )
    if code == "daily_trial_limit_reached":
        return HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS, detail=message
        )
    return HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=message)
