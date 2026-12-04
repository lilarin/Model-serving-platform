from collections.abc import AsyncIterator
from typing import Annotated
from uuid import UUID

import httpx
from common.middlewares.response_wrapper import wrap_response
from common.schemas.inference import (
    ChatTaskRequest,
    TaskAccepted,
    TaskResult,
    TaskStreamCompleted,
    TaskStreamEvent,
    TaskStreamFailed,
)
from common.schemas.responses import UniformResponseSchema
from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.responses import StreamingResponse

from app.dependencies.services import inference_service
from src.enums.task_state import TaskState
from src.schemas.tasks import ChatInput, GenerationParameters, NoAdapter
from src.schemas.tasks import ChatMessage as InferenceChatMessage
from src.services.inference import (
    InferenceService,
    RuntimeUnavailable,
    TaskIdempotencyConflict,
    TaskValidationError,
)

router = APIRouter()


@router.post(
    "/tasks",
    response_model=UniformResponseSchema[TaskAccepted],
    status_code=status.HTTP_202_ACCEPTED,
)
@wrap_response
async def create_task(
    body: ChatTaskRequest,
    service: Annotated[InferenceService, Depends(inference_service)],
) -> TaskAccepted:
    try:
        accepted = await service.create(
            body.tenant_id,
            body.deployment_id,
            ChatInput(
                kind="chat",
                messages=[
                    InferenceChatMessage(role=message.role, content=message.content)
                    for message in body.messages
                ],
                stream=body.stream,
            ),
            GenerationParameters(
                max_output_tokens=body.max_completion_tokens,
                temperature=body.temperature,
            ),
            NoAdapter(kind="none"),
            body.idempotency_key,
            body.task_id,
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
            detail="catalog or tokenizer service unavailable",
        ) from error
    except httpx.HTTPError as error:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="catalog or tokenizer service unavailable",
        ) from error
    except ValueError as error:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="catalog or tokenizer response was invalid",
        ) from error

    return TaskAccepted(
        task_id=accepted.task_id,
        state=accepted.state,
        accepted_at=accepted.accepted_at,
    )


@router.get(
    "/tasks/{task_id}/result",
    response_model=UniformResponseSchema[TaskResult],
)
@wrap_response
async def get_task_result(
    task_id: UUID,
    tenant_id: UUID,
    request: Request,
    service: Annotated[InferenceService, Depends(inference_service)],
) -> TaskResult:
    runtime = request.app.state.runtime
    pubsub = await runtime.stream_notifier.subscribe(task_id)
    try:
        while True:
            try:
                task = await service.get(task_id, tenant_id)
            except LookupError as error:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND, detail="task not found"
                ) from error

            if task.state == TaskState.SUCCEEDED:
                return TaskResult(
                    task_id=task_id,
                    output=task.output,
                    input_tokens=task.input_tokens,
                    output_tokens=task.output_tokens,
                    completed_at=task.completed_at,
                )
            if task.state == TaskState.FAILED:
                raise HTTPException(
                    status_code=status.HTTP_502_BAD_GATEWAY, detail=task.message
                )

            await pubsub.get_message(
                ignore_subscribe_messages=True,
                timeout=runtime.settings.stream_heartbeat_seconds,
            )
    finally:
        await pubsub.aclose()


@router.get("/tasks/{task_id}/events")
async def get_task_events(
    task_id: UUID,
    tenant_id: UUID,
    request: Request,
    service: Annotated[InferenceService, Depends(inference_service)],
) -> StreamingResponse:
    try:
        await service.get(task_id, tenant_id)
    except LookupError as error:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="task not found"
        ) from error

    return StreamingResponse(
        stream_task_events(request, service, task_id, tenant_id),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


async def stream_task_events(
    request: Request,
    service: InferenceService,
    task_id: UUID,
    tenant_id: UUID,
) -> AsyncIterator[str]:
    runtime = request.app.state.runtime
    pubsub = await runtime.stream_notifier.subscribe(task_id)
    sequence = -1
    try:
        while True:
            records = await service.stream_events(
                task_id, tenant_id, sequence, runtime.settings.max_page_size
            )
            for record in records:
                sequence = record.sequence
                event = TaskStreamEvent.model_validate(
                    {
                        "sequence": sequence,
                        "event": record.event.model_dump(),
                    }
                )
                yield f"event: {record.event.kind}\ndata: {event.model_dump_json()}\n\n"
                if record.event.kind in {"completed", "failed"}:
                    return

            if len(records) == runtime.settings.max_page_size:
                continue

            try:
                state = await service.get(task_id, tenant_id)
            except LookupError:
                return
            if state.state == TaskState.FAILED and (
                not records or records[-1].event.kind != "failed"
            ):
                event = TaskStreamEvent(
                    sequence=sequence + 1,
                    event=TaskStreamFailed(
                        kind="failed", code=state.code, message=state.message
                    ),
                )
                yield f"event: failed\ndata: {event.model_dump_json()}\n\n"
                return
            if state.state == TaskState.SUCCEEDED:
                if records and records[-1].event.kind == "completed":
                    return
                event = TaskStreamEvent(
                    sequence=sequence + 1,
                    event=TaskStreamCompleted(
                        kind="completed",
                        input_tokens=state.input_tokens,
                        output_tokens=state.output_tokens,
                    ),
                )
                yield f"event: completed\ndata: {event.model_dump_json()}\n\n"
                return

            message = await pubsub.get_message(
                ignore_subscribe_messages=True,
                timeout=runtime.settings.stream_heartbeat_seconds,
            )
            if message is None:
                yield ": keep-alive\n\n"
    finally:
        await pubsub.aclose()
