from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status

from app.dependencies.services import tenant_administration_service
from app.schemas.admin import Page, TenantAccountView
from src.services.admin_tenants import TenantAdministrationService

router = APIRouter()


@router.get("/tenants", response_model=Page[TenantAccountView])
async def list_tenants(
    request: Request,
    page: Annotated[int, Query(gt=0)],
    limit: Annotated[int, Query(gt=0)],
    service: Annotated[
        TenantAdministrationService, Depends(tenant_administration_service)
    ],
) -> Page[TenantAccountView]:
    if limit > request.app.state.settings.max_page_size:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="limit exceeds configured maximum",
        )
    items, total = await service.list_tenants(page, limit)
    return Page[TenantAccountView](
        items=[
            TenantAccountView.model_validate(item, from_attributes=True)
            for item in items
        ],
        page=page,
        limit=limit,
        total=total,
    )
