from datetime import date
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Request

from app.dataclasses.identity import RequestIdentity
from app.dependencies.identity import current_identity
from app.dependencies.services import billing_service
from app.schemas.billing import Page
from app.schemas.usage import (
    DailyUsage,
    UsageCostReport,
    UsageCostSeries,
    UsageDeployment,
    UsageRequest,
)
from src.services.billing import BillingService

router = APIRouter()


@router.get("/daily", response_model=list[DailyUsage])
async def daily_usage(
    request: Request,
    identity: Annotated[RequestIdentity, Depends(current_identity)],
    service: Annotated[BillingService, Depends(billing_service)],
    days: int = Query(gt=0),
) -> list[DailyUsage]:
    if days > request.app.state.runtime.settings.max_page_size:
        raise HTTPException(status_code=422, detail="days exceeds configured maximum")
    return [
        DailyUsage.model_validate(row)
        for row in await service.usage_daily(identity.tenant_id, days)
    ]


@router.get("/models", response_model=list[UsageDeployment])
async def usage_models(
    identity: Annotated[RequestIdentity, Depends(current_identity)],
    service: Annotated[BillingService, Depends(billing_service)],
) -> list[UsageDeployment]:
    return [
        UsageDeployment(deployment_id=deployment_id, deployment_name=name)
        for deployment_id, name in await service.usage_models(identity.tenant_id)
    ]


@router.get("/costs", response_model=UsageCostReport)
async def usage_costs(
    identity: Annotated[RequestIdentity, Depends(current_identity)],
    service: Annotated[BillingService, Depends(billing_service)],
    start_date: date,
    end_date: date,
    deployment_id: Annotated[list[UUID] | None, Query()] = None,
) -> UsageCostReport:
    try:
        series = await service.usage_costs(
            identity.tenant_id, start_date, end_date, deployment_id or []
        )
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
    return UsageCostReport(
        start_date=start_date,
        end_date=end_date,
        series=[UsageCostSeries.model_validate(item) for item in series],
    )


@router.get("/requests", response_model=Page[UsageRequest])
async def usage_requests(
    request: Request,
    identity: Annotated[RequestIdentity, Depends(current_identity)],
    service: Annotated[BillingService, Depends(billing_service)],
    page: int = Query(gt=0),
    limit: int = Query(gt=0),
    start_date: date | None = None,
    end_date: date | None = None,
    deployment_id: Annotated[list[UUID] | None, Query()] = None,
    q: str | None = Query(default=None, max_length=256),
) -> Page[UsageRequest]:
    if limit > request.app.state.runtime.settings.max_page_size:
        raise HTTPException(status_code=422, detail="limit exceeds configured maximum")
    try:
        items, total = await service.usage_requests(
            identity.tenant_id,
            page,
            limit,
            start_date,
            end_date,
            deployment_id or [],
            q.strip() or None if q else None,
        )
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
    return Page(
        items=[UsageRequest.model_validate(item, from_attributes=True) for item in items],
        page=page,
        limit=limit,
        total=total,
    )
