from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status

from app.dataclasses.identity import RequestIdentity
from app.dependencies.identity import current_identity
from app.dependencies.services import billing_service
from app.schemas.billing import (
    BalanceResponse,
    Page,
    PublicLedgerResponse,
)
from src.exceptions.billing import WalletNotFound
from src.services.billing import BillingService

router = APIRouter()


@router.get("/balance", response_model=BalanceResponse)
async def balance(
    identity: Annotated[RequestIdentity, Depends(current_identity)],
    service: Annotated[BillingService, Depends(billing_service)],
) -> BalanceResponse:
    try:
        wallet = await service.balance(identity.tenant_id)
    except WalletNotFound as error:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="wallet not found"
        ) from error
    return BalanceResponse(
        tenant_id=identity.tenant_id,
        available_eur=wallet.available_eur,
        reserved_eur=wallet.reserved_eur,
        updated_at=wallet.updated_at,
    )


@router.get("/ledger", response_model=Page[PublicLedgerResponse])
async def ledger(
    request: Request,
    identity: Annotated[RequestIdentity, Depends(current_identity)],
    service: Annotated[BillingService, Depends(billing_service)],
    page: Annotated[int, Query(gt=0)],
    limit: Annotated[int, Query(gt=0)],
    expenses_only: bool = False,
) -> Page[PublicLedgerResponse]:
    if limit > request.app.state.runtime.settings.max_page_size:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="limit exceeds configured maximum",
        )
    offset = (page - 1) * limit
    rows = await service.ledger(identity.tenant_id, offset, limit, expenses_only)
    total = await service.ledger_count(identity.tenant_id, expenses_only)
    return Page(
        items=[
            PublicLedgerResponse(
                id=row.id,
                task_id=row.task_id if row.task_id is not None else "account",
                kind=row.kind.value,
                amount_eur=row.amount_eur,
                available_delta_eur=row.available_delta_eur,
                reserved_delta_eur=row.reserved_delta_eur,
                input_tokens=row.input_tokens,
                output_tokens=row.output_tokens,
                created_at=row.created_at,
            )
            for row in rows
        ],
        page=page,
        limit=limit,
        total=total,
    )
