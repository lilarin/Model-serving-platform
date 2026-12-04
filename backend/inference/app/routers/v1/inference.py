from typing import Annotated
from uuid import UUID, uuid4

import httpx
from common.enums.billing import ReservationOperation
from fastapi import (
    APIRouter,
    Depends,
    Header,
    HTTPException,
    Query,
    Request,
    status,
)
from pydantic import TypeAdapter

from app.dependencies.services import inference_service, tenant_id
from app.schemas.pagination import Page
from app.schemas.tasks import (
    CreateTaskRequest,
    TaskAccepted,
    TaskHistoryFailed,
    TaskHistoryItem,
    TaskHistoryQueued,
    TaskHistoryRunning,
    TaskHistorySucceeded,
    TaskHistoryUsage,
    TaskResponse,
    TaskResultResponse,
    TaskResultUsage,
)
from src.dataclasses.task_status import TaskHistoryRecord
from src.enums.task_state import TaskState
from src.schemas.task_status import FailedRecord, RunningRecord, SucceededRecord
from src.schemas.tasks import AdapterSelection
from src.services.inference import (
    InferenceService,
    RuntimeUnavailable,
    TaskIdempotencyConflict,
    TaskResultNotReady,
    TaskValidationError,
)

router = APIRouter()


async def _create_task(
    service: InferenceService,
    tenant: UUID,
    body: CreateTaskRequest,
    idempotency_key: str | None,
    operation: ReservationOperation = ReservationOperation.BILLABLE,
) -> TaskAccepted:
    try:
        result = await service.create(
            tenant,
            body.deployment_id,
            body.input,
            body.generation,
            body.adapter,
            idempotency_key or str(uuid4()),
            uuid4(),
            operation,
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
        task_id=result.task_id,
        state=result.state,
        accepted_at=result.accepted_at,
    )


def _history_item(record: TaskHistoryRecord) -> TaskHistoryItem:
    if record.result is not None:
        status_value = TaskHistorySucceeded(
            state="succeeded",
            output=record.result.text,
            completed_at=record.result.completed_at,
            usage=TaskHistoryUsage(
                prompt_tokens=record.result.input_tokens,
                completion_tokens=record.result.output_tokens,
            ),
        )
    elif record.failure is not None:
        status_value = TaskHistoryFailed(
            state="failed",
            code="internal_error",
            message=record.failure.message,
            completed_at=record.failure.completed_at,
        )
    elif record.state == TaskState.RUNNING:
        if record.attempt is None or record.worker_id is None:
            raise RuntimeError("running task has no active worker attempt")
        status_value = TaskHistoryRunning(
            state="running", attempt=record.attempt, worker_id=record.worker_id
        )
    else:
        status_value = TaskHistoryQueued(state="queued")
    return TaskHistoryItem(
        task_id=record.task_id,
        accepted_at=record.accepted_at,
        deployment_revision_id=record.deployment_revision_id,
        model_version_id=record.model_version_id,
        adapter=TypeAdapter(AdapterSelection).validate_python(record.adapter),
        status=status_value,
    )


@router.get("/{task_id}", response_model=TaskResponse)
async def get_task(
    task_id: UUID,
    service: Annotated[InferenceService, Depends(inference_service)],
    tenant: Annotated[UUID, Depends(tenant_id)],
) -> TaskResponse:
    try:
        record = await service.get_details(task_id, tenant)
    except LookupError as error:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="task not found"
        ) from error
    status_record = record.status
    if isinstance(status_record, SucceededRecord):
        status_value = TaskHistorySucceeded(
            state="succeeded",
            output=status_record.output,
            completed_at=status_record.completed_at,
            usage=TaskHistoryUsage(
                prompt_tokens=status_record.input_tokens,
                completion_tokens=status_record.output_tokens,
            ),
        )
    elif isinstance(status_record, FailedRecord):
        status_value = TaskHistoryFailed(
            state="failed",
            code="internal_error",
            message=status_record.message,
            completed_at=status_record.completed_at,
        )
    elif isinstance(status_record, RunningRecord):
        status_value = TaskHistoryRunning(
            state="running",
            attempt=status_record.attempt,
            worker_id=status_record.worker_id,
        )
    else:
        status_value = TaskHistoryQueued(state="queued")
    return TaskResponse(
        task_id=record.task_id,
        deployment_id=record.deployment_id,
        status=status_value,
    )


@router.get("", response_model=Page[TaskHistoryItem])
async def list_tasks(
    request: Request,
    service: Annotated[InferenceService, Depends(inference_service)],
    tenant: Annotated[UUID, Depends(tenant_id)],
    page: int = Query(gt=0),
    limit: int = Query(gt=0),
) -> Page[TaskHistoryItem]:
    settings = request.app.state.runtime.settings
    if limit > settings.max_page_size:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="limit exceeds configured maximum",
        )
    records, total = await service.list_tasks(tenant, page, limit)
    return Page(
        items=[_history_item(record) for record in records],
        page=page,
        limit=limit,
        total=total,
    )


@router.get("/{task_id}/result", response_model=TaskResultResponse)
async def get_task_result(
    task_id: UUID,
    service: Annotated[InferenceService, Depends(inference_service)],
    tenant: Annotated[UUID, Depends(tenant_id)],
) -> TaskResultResponse:
    try:
        result = await service.get_result(task_id, tenant)
    except TaskResultNotReady as error:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail="result_not_ready"
        ) from error
    except LookupError as error:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail="result_not_ready"
        ) from error
    return TaskResultResponse(
        task_id=task_id,
        text=result.text,
        completed_at=result.completed_at,
        usage=TaskResultUsage(
            prompt_tokens=result.input_tokens,
            completion_tokens=result.output_tokens,
        ),
    )


@router.post("", response_model=TaskAccepted, status_code=status.HTTP_202_ACCEPTED)
async def create_task(
    body: CreateTaskRequest,
    service: Annotated[InferenceService, Depends(inference_service)],
    tenant: Annotated[UUID, Depends(tenant_id)],
    idempotency_key: Annotated[
        str | None, Header(alias="Idempotency-Key", min_length=1, max_length=255)
    ] = None,
) -> TaskAccepted:
    return await _create_task(service, tenant, body, idempotency_key)


@router.post("/try", response_model=TaskAccepted, status_code=status.HTTP_202_ACCEPTED)
async def create_trial_task(
    body: CreateTaskRequest,
    service: Annotated[InferenceService, Depends(inference_service)],
    tenant: Annotated[UUID, Depends(tenant_id)],
    idempotency_key: Annotated[
        str | None, Header(alias="Idempotency-Key", min_length=1, max_length=255)
    ] = None,
) -> TaskAccepted:
    return await _create_task(
        service,
        tenant,
        body,
        idempotency_key,
        ReservationOperation.TRIAL,
    )
