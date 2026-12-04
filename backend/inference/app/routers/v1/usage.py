from datetime import date
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import TypeAdapter

from app.dependencies.services import tenant_id, usage_service
from app.schemas.pagination import Page
from app.schemas.usage import (
    DailyUsage,
    UsageCostDay,
    UsageCostReport,
    UsageCostSeries,
    UsageDeployment,
    UsageFailed,
    UsageQueued,
    UsageRequestDetail,
    UsageRunning,
    UsageStatus,
    UsageSucceeded,
    UsageTokenCounts,
)
from src.dataclasses.usage import UsageRequestRecord
from src.enums.task_state import TaskState
from src.schemas.tasks import TaskInput
from src.services.usage import UsageService

router = APIRouter()


def _request_detail(record: UsageRequestRecord) -> UsageRequestDetail:
    if record.state in {TaskState.AWAITING_RESERVATION, TaskState.QUEUED}:
        status_value: UsageStatus = UsageQueued(state="queued")
    elif record.state == TaskState.RUNNING:
        if record.attempt is None or record.worker_id is None:
            raise RuntimeError("running task has no active worker attempt")
        status_value = UsageRunning(
            state="running", attempt=record.attempt, worker_id=record.worker_id
        )
    elif record.state == TaskState.SUCCEEDED:
        if record.output is None or record.completed_at is None:
            raise RuntimeError("succeeded task has no persisted result")
        status_value = UsageSucceeded(
            state="succeeded",
            output=record.output,
            completed_at=record.completed_at,
            usage=UsageTokenCounts(
                prompt_tokens=record.input_tokens,
                completion_tokens=record.output_tokens,
            ),
        )
    else:
        if record.failure is None:
            raise RuntimeError("failed task has no persisted failure")
        status_value = UsageFailed(
            state="failed",
            code=record.failure.code,
            message=record.failure.message,
            completed_at=record.failure.completed_at,
        )
    return UsageRequestDetail(
        task_id=record.task_id,
        deployment_id=record.deployment_id,
        deployment_name=record.deployment_name,
        accepted_at=record.accepted_at,
        input=TypeAdapter(TaskInput).validate_python(record.input_payload),
        status=status_value,
        is_trial=record.is_trial,
        charged_eur=record.charged_eur,
        input_tokens=record.input_tokens,
        output_tokens=record.output_tokens,
        output=record.output,
    )


@router.get("/daily", response_model=list[DailyUsage])
async def daily_usage(
    service: Annotated[UsageService, Depends(usage_service)],
    tenant: Annotated[UUID, Depends(tenant_id)],
    days: int = Query(gt=0),
) -> list[DailyUsage]:
    try:
        return [
            DailyUsage.model_validate(item)
            for item in await service.daily(tenant, days)
        ]
    except ValueError as error:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(error)
        ) from error


@router.get("/models", response_model=list[UsageDeployment])
async def usage_models(
    service: Annotated[UsageService, Depends(usage_service)],
    tenant: Annotated[UUID, Depends(tenant_id)],
) -> list[UsageDeployment]:
    return [
        UsageDeployment(
            deployment_id=item.deployment_id,
            deployment_name=item.deployment_name,
        )
        for item in await service.models(tenant)
    ]


@router.get("/costs", response_model=UsageCostReport)
async def usage_costs(
    service: Annotated[UsageService, Depends(usage_service)],
    tenant: Annotated[UUID, Depends(tenant_id)],
    start_date: date,
    end_date: date,
    deployment_id: Annotated[list[UUID] | None, Query()] = None,
) -> UsageCostReport:
    try:
        start, end, series = await service.costs(
            tenant, start_date, end_date, deployment_id or []
        )
    except ValueError as error:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(error)
        ) from error
    return UsageCostReport(
        start_date=start,
        end_date=end,
        series=[
            UsageCostSeries(
                deployment_id=item.deployment_id,
                deployment_name=item.deployment_name,
                points=[UsageCostDay.model_validate(point) for point in item.points],
            )
            for item in series
        ],
    )


@router.get("/requests", response_model=Page[UsageRequestDetail])
async def usage_requests(
    service: Annotated[UsageService, Depends(usage_service)],
    tenant: Annotated[UUID, Depends(tenant_id)],
    page: int = Query(gt=0),
    limit: int = Query(gt=0),
    start_date: date | None = None,
    end_date: date | None = None,
    deployment_id: Annotated[list[UUID] | None, Query()] = None,
    q: str | None = Query(default=None, max_length=256),
) -> Page[UsageRequestDetail]:
    try:
        items, total = await service.requests(
            tenant,
            page,
            limit,
            start_date,
            end_date,
            deployment_id or [],
            q,
        )
    except ValueError as error:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(error)
        ) from error
    return Page(
        items=[_request_detail(item) for item in items],
        page=page,
        limit=limit,
        total=total,
    )


@router.get("/requests/{task_id}", response_model=UsageRequestDetail)
async def usage_request_detail(
    task_id: UUID,
    service: Annotated[UsageService, Depends(usage_service)],
    tenant: Annotated[UUID, Depends(tenant_id)],
) -> UsageRequestDetail:
    try:
        return _request_detail(await service.request(tenant, task_id))
    except LookupError as error:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="request not found"
        ) from error
