from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.dependencies.services import admin_tenant_id, audit_service
from app.schemas.audit import AuditEvent
from app.schemas.pagination import Page
from src.services.audit import AuditService

router = APIRouter()


@router.get("/audit", response_model=Page[AuditEvent])
async def audit_events(
    tenant: Annotated[UUID, Depends(admin_tenant_id)],
    service: Annotated[AuditService, Depends(audit_service)],
    page: int = Query(gt=0),
    limit: int = Query(gt=0),
) -> Page[AuditEvent]:
    try:
        items, total = await service.list(tenant, page, limit)
    except ValueError as error:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(error)
        ) from error
    return Page(
        items=[
            AuditEvent(
                event_id=item.event_id,
                event_type=item.event_type,
                aggregate_id=item.aggregate_id,
                created_at=item.created_at,
            )
            for item in items
        ],
        page=page,
        limit=limit,
        total=total,
    )
