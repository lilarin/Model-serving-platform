from datetime import UTC, datetime
from typing import Annotated
from uuid import UUID, uuid4

import httpx
from common.enums.billing import ReservationOperation
from common.schemas.runtime import ReadyRuntime
from fastapi import APIRouter, Depends, HTTPException, Request

from app.dependencies.services import tenant_id
from app.schemas.tasks import CreateTaskRequest
from src.integrations.request_reply import submit
from src.schemas.request import InferenceReply, InferenceRequest

router = APIRouter()


@router.post("/try")
async def try_inference(
    body: CreateTaskRequest,
    request: Request,
    tenant: Annotated[UUID, Depends(tenant_id)],
) -> dict[str, object]:
    runtime = request.app.state.runtime
    try:
        snapshot = await runtime.catalog.snapshot(tenant, body.deployment_id)
        directory = await runtime.catalog.deployment_directory(tenant)
        deployment = next(
            (
                item
                for item in directory.deployments
                if item.deployment_id == body.deployment_id
            ),
            None,
        )
        if deployment is None:
            raise HTTPException(status_code=404, detail="model not found")
        if body.input.kind == "chat" and body.input.stream and not snapshot.streaming:
            raise HTTPException(
                status_code=422,
                detail="streaming is not supported by deployment",
            )
        if body.generation.max_output_tokens > snapshot.max_output_tokens:
            raise HTTPException(
                status_code=422,
                detail="max_output_tokens exceeds deployment limit",
            )
        if body.generation.temperature > snapshot.max_temperature:
            raise HTTPException(
                status_code=422, detail="temperature exceeds deployment limit"
            )
        input_length = (
            len(body.input.text)
            if body.input.kind == "text"
            else sum(len(message.content) for message in body.input.messages)
        )
        if input_length > snapshot.max_input_characters:
            raise HTTPException(
                status_code=422, detail="input exceeds deployment limit"
            )
        if body.adapter.kind == "lora":
            raise HTTPException(status_code=422, detail="LoRA adapter is not enabled")
        if not isinstance(snapshot.runtime, ReadyRuntime):
            raise HTTPException(
                status_code=503, detail="deployment runtime unavailable"
            )
        messages = (
            [{"role": "user", "content": body.input.text}]
            if body.input.kind == "text"
            else [message.model_dump() for message in body.input.messages]
        )
        input_tokens = await runtime.catalog.tokenize(
            snapshot.deployment_revision_id, messages
        )
    except HTTPException:
        raise
    except httpx.HTTPStatusError as error:
        raise HTTPException(
            status_code=404 if error.response.status_code == 404 else 503,
            detail="catalog or tokenizer service unavailable",
        ) from error
    except (httpx.HTTPError, ValueError) as error:
        raise HTTPException(
            status_code=503, detail="catalog or tokenizer service unavailable"
        ) from error
    task_id = uuid4()
    accepted_at = datetime.now(UTC)
    payload = InferenceRequest(
        task_id=task_id,
        tenant_id=tenant,
        deployment_id=body.deployment_id,
        deployment_name=deployment.name,
        snapshot=snapshot,
        input=body.input,
        generation=body.generation,
        input_tokens=input_tokens,
        operation=ReservationOperation.TRIAL,
        accepted_at=accepted_at,
    )
    reply_queue = await submit(runtime.channel, payload, runtime.exchange)
    try:
        message = await reply_queue.get(
            timeout=runtime.settings.inference_timeout_seconds, fail=True
        )
        async with message.process():
            result = InferenceReply.model_validate_json(message.body)
        if result.kind == "error":
            if result.code == "daily_trial_limit_reached":
                raise HTTPException(status_code=429, detail=result.message)
            raise HTTPException(status_code=502, detail=result.message)
        return {
            "task_id": task_id,
            "output": result.output,
            "input_tokens": result.input_tokens,
            "output_tokens": result.output_tokens,
            "completed_at": result.completed_at,
        }
    except TimeoutError as error:
        raise HTTPException(status_code=504, detail="inference timed out") from error
    finally:
        await reply_queue.delete()
