from typing import Annotated
from uuid import UUID

import httpx
from common.enums.billing import ReservationOperation
from common.schemas.inference_messages import InferenceRequest
from common.schemas.inference_tasks import (
    InferenceLimitExceeded,
    validate_inference_limits,
)
from common.schemas.runtime import ReadyRuntime
from fastapi import APIRouter, Depends, HTTPException, Request

from app.dependencies.services import tenant_id
from app.schemas.tasks import CreateTaskRequest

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
        validate_inference_limits(
            body.input, body.generation, snapshot, "max_output_tokens"
        )
        if body.adapter.kind == "lora":
            raise HTTPException(status_code=422, detail="LoRA adapter is not enabled")
        if not isinstance(snapshot.runtime, ReadyRuntime):
            raise HTTPException(
                status_code=503, detail="deployment runtime unavailable"
            )
        input_tokens = await runtime.catalog.tokenize(
            snapshot.deployment_revision_id, body.input.tokenization_messages
        )
        available_output_tokens = snapshot.max_output_tokens - input_tokens
        if available_output_tokens < 1:
            raise HTTPException(
                status_code=422,
                detail="input leaves no room for model output",
            )
        generation = body.generation.model_copy(
            update={
                "max_output_tokens": min(
                    body.generation.max_output_tokens,
                    available_output_tokens,
                )
            }
        )
    except InferenceLimitExceeded as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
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
    payload = InferenceRequest.prepare(
        tenant,
        snapshot,
        body.input,
        generation,
        input_tokens,
        ReservationOperation.TRIAL,
    )
    try:
        result = await runtime.inference.request(
            payload, runtime.settings.inference_timeout_seconds
        )
        if result.kind == "error":
            if result.code == "daily_trial_limit_reached":
                raise HTTPException(status_code=429, detail=result.message)
            raise HTTPException(status_code=502, detail=result.message)
        return {
            "task_id": payload.task_id,
            "output": result.output,
            "input_tokens": result.input_tokens,
            "output_tokens": result.output_tokens,
            "completed_at": result.completed_at,
        }
    except TimeoutError as error:
        raise HTTPException(status_code=504, detail="inference timed out") from error
    except ValueError as error:
        raise HTTPException(status_code=502, detail=str(error)) from error
