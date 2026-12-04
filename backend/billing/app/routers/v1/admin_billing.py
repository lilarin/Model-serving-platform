from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends

from app.dependencies.services import billing_service
from app.schemas.billing import (
    AdminWalletSummariesRequest,
    AdminWalletSummaryResponse,
    BalanceResponse,
    CreditRequest,
    RateResponse,
    RateUpdate,
)
from src.services.billing import BillingService

router = APIRouter()


@router.post(
    "/tenant-wallets",
    response_model=list[AdminWalletSummaryResponse],
)
async def tenant_wallets(
    payload: AdminWalletSummariesRequest,
    service: Annotated[BillingService, Depends(billing_service)],
) -> list[AdminWalletSummaryResponse]:
    rows = await service.wallet_summaries(payload.tenant_ids)
    return [
        AdminWalletSummaryResponse.model_validate(row, from_attributes=True)
        for row in rows
    ]


@router.get("/rates", response_model=list[RateResponse])
async def rates(
    service: Annotated[BillingService, Depends(billing_service)],
) -> list[RateResponse]:
    rows = await service.rates()
    return [RateResponse.model_validate(row, from_attributes=True) for row in rows]


@router.put(
    "/deployments/{deployment_id}/rate",
    response_model=RateResponse,
)
async def update_rate(
    deployment_id: UUID,
    payload: RateUpdate,
    service: Annotated[BillingService, Depends(billing_service)],
) -> RateResponse:
    rate = await service.set_rate(
        deployment_id,
        payload.input_eur_per_million,
        payload.output_eur_per_million,
    )
    return RateResponse.model_validate(rate, from_attributes=True)


@router.post(
    "/tenants/{tenant_id}/credits",
    response_model=BalanceResponse,
)
async def credit_tenant(
    tenant_id: UUID,
    payload: CreditRequest,
    service: Annotated[BillingService, Depends(billing_service)],
) -> BalanceResponse:
    wallet = await service.credit(tenant_id, payload.amount_eur)
    return BalanceResponse(
        tenant_id=tenant_id,
        available_eur=wallet.available_eur,
        reserved_eur=wallet.reserved_eur,
        updated_at=wallet.updated_at,
    )
