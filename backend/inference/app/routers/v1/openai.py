import asyncio
import json
from collections.abc import AsyncIterator
from datetime import UTC, datetime
from typing import Annotated
from uuid import UUID, uuid4

import aio_pika
import httpx
from common.enums.billing import ReservationOperation
from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import StreamingResponse

from app.dependencies.services import tenant_id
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
from src.integrations.request_reply import submit
from src.schemas.request import InferenceReply, InferenceRequest
from src.schemas.tasks import ChatInput, GenerationParameters

router = APIRouter()


@router.get("/models")
async def list_models(
    request: Request, tenant: Annotated[UUID, Depends(tenant_id)]
) -> OpenAIModelList:
    runtime: InferenceRuntime = request.app.state.runtime
    try:
        directory, rates = await asyncio.gather(
            runtime.catalog.deployment_directory(tenant), runtime.billing.rates()
        )
    except (httpx.HTTPError, ValueError) as error:
        raise HTTPException(
            status_code=503, detail="model catalog or billing service unavailable"
        ) from error
    priced = {rate.deployment_id for rate in rates}
    return OpenAIModelList(
        data=[
            OpenAIModel(
                id=item.name, owned_by="platform", capabilities=item.capabilities
            )
            for item in directory.deployments
            if item.deployment_id in priced
        ]
    )


@router.post("/chat/completions", response_model=ChatCompletionResponse)
async def chat_completions(
    body: ChatCompletionRequest,
    request: Request,
    tenant: Annotated[UUID, Depends(tenant_id)],
) -> ChatCompletionResponse | StreamingResponse:
    runtime: InferenceRuntime = request.app.state.runtime
    try:
        directory = await runtime.catalog.deployment_directory(tenant)
        matches = [item for item in directory.deployments if item.name == body.model]
        if not matches:
            raise HTTPException(status_code=404, detail="model not found")
        if len(matches) != 1:
            raise HTTPException(status_code=409, detail="model name is ambiguous")
        deployment = matches[0]
        if body.temperature and not deployment.capabilities.temperature:
            raise HTTPException(
                status_code=422,
                detail="temperature is not supported by this deployment",
            )
        snapshot = await runtime.catalog.snapshot(tenant, deployment.deployment_id)
        if body.stream and not snapshot.streaming:
            raise HTTPException(
                status_code=422,
                detail="streaming is not supported by deployment",
            )
        if body.max_completion_tokens > snapshot.max_output_tokens:
            raise HTTPException(
                status_code=422,
                detail="max_completion_tokens exceeds deployment limit",
            )
        if body.temperature > snapshot.max_temperature:
            raise HTTPException(
                status_code=422, detail="temperature exceeds deployment limit"
            )
        messages = [message.model_dump() for message in body.messages]
        input_length = sum(len(message["content"]) for message in messages)
        if input_length > snapshot.max_input_characters:
            raise HTTPException(
                status_code=422, detail="input exceeds deployment limit"
            )
        input_tokens = await runtime.catalog.tokenize(
            snapshot.deployment_revision_id, messages
        )
    except HTTPException:
        raise
    except httpx.HTTPStatusError as error:
        raise HTTPException(
            status_code=404 if error.response.status_code == 404 else 503,
            detail="model catalog unavailable",
        ) from error
    except (httpx.HTTPError, ValueError) as error:
        raise HTTPException(
            status_code=503, detail="model catalog or tokenizer service unavailable"
        ) from error

    task_id = uuid4()
    accepted_at = datetime.now(UTC)
    task_input = ChatInput(kind="chat", messages=body.messages, stream=body.stream)
    payload = InferenceRequest(
        task_id=task_id,
        tenant_id=tenant,
        deployment_id=deployment.deployment_id,
        deployment_name=deployment.name,
        snapshot=snapshot,
        input=task_input,
        generation=GenerationParameters(
            max_output_tokens=body.max_completion_tokens, temperature=body.temperature
        ),
        input_tokens=input_tokens,
        operation=ReservationOperation.BILLABLE,
        accepted_at=accepted_at,
    )
    try:
        reply_queue = await submit(runtime.channel, payload, runtime.exchange)
    except Exception as error:
        raise HTTPException(
            status_code=503, detail="inference queue unavailable"
        ) from error

    chat_id = f"chatcmpl-{uuid4().hex}"
    created = int(accepted_at.timestamp())
    if body.stream:
        return StreamingResponse(
            stream_replies(reply_queue, chat_id, created, body.model, task_id),
            media_type="text/event-stream",
            headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
        )
    try:
        message = await reply_queue.get(
            timeout=runtime.settings.inference_timeout_seconds, fail=True
        )
    except TimeoutError as error:
        await reply_queue.delete()
        raise HTTPException(status_code=504, detail="inference timed out") from error
    async with message.process():
        if message.correlation_id != str(task_id):
            raise HTTPException(
                status_code=502, detail="inference reply correlation mismatch"
            )
        result = InferenceReply.model_validate_json(message.body)
    await reply_queue.delete()
    if result.kind == "error":
        raise failure(
            result.code or "internal_error", result.message or "inference failed"
        )
    return ChatCompletionResponse(
        id=chat_id,
        created=int((result.completed_at or accepted_at).timestamp()),
        model=body.model,
        choices=[
            ChatCompletionChoice(
                message=ChatCompletionMessage(content=result.output or "")
            )
        ],
        usage=ChatCompletionUsage(
            prompt_tokens=result.input_tokens or 0,
            completion_tokens=result.output_tokens or 0,
            total_tokens=(result.input_tokens or 0) + (result.output_tokens or 0),
        ),
    )


async def stream_replies(
    queue: aio_pika.abc.AbstractQueue,
    chat_id: str,
    created: int,
    model: str,
    task_id: UUID,
) -> AsyncIterator[str]:
    try:
        yield sse(chunk(chat_id, created, model, {"role": "assistant"}, None))
        async with queue.iterator() as iterator:
            async for message in iterator:
                async with message.process():
                    if message.correlation_id != str(task_id):
                        raise RuntimeError("inference reply correlation mismatch")
                    result = InferenceReply.model_validate_json(message.body)
                    if result.kind == "delta":
                        yield sse(
                            chunk(
                                chat_id,
                                created,
                                model,
                                {"content": result.content or ""},
                                None,
                            )
                        )
                    elif result.kind == "completed":
                        input_tokens = result.input_tokens or 0
                        output_tokens = result.output_tokens or 0
                        usage = {
                            "prompt_tokens": input_tokens,
                            "completion_tokens": output_tokens,
                            "total_tokens": input_tokens + output_tokens,
                        }
                        yield sse(chunk(chat_id, created, model, {}, "stop", usage))
                        yield sse("[DONE]")
                        return
                    else:
                        yield sse(
                            {
                                "error": {
                                    "message": result.message,
                                    "type": "server_error",
                                    "param": None,
                                    "code": result.code,
                                }
                            }
                        )
                        yield sse("[DONE]")
                        return
    finally:
        await queue.delete()


def chunk(
    chat_id: str,
    created: int,
    model: str,
    delta: dict[str, str],
    finish_reason: str | None,
    usage: dict[str, int] | None = None,
) -> dict[str, object]:
    value: dict[str, object] = {
        "id": chat_id,
        "object": "chat.completion.chunk",
        "created": created,
        "model": model,
        "choices": [{"index": 0, "delta": delta, "finish_reason": finish_reason}],
    }
    if usage is not None:
        value["usage"] = usage
    return value


def sse(payload: object) -> str:
    return f"data: {json.dumps(payload, separators=(',', ':'))}\n\n"


def failure(code: str, message: str) -> HTTPException:
    if code == "insufficient_balance":
        return HTTPException(status_code=402, detail=message)
    if code == "daily_trial_limit_reached":
        return HTTPException(status_code=429, detail=message)
    return HTTPException(status_code=502, detail=message)
