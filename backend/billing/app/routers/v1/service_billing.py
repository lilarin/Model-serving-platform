from typing import Annotated
from uuid import UUID

from common.middlewares.response_wrapper import wrap_response
from common.schemas.billing import (
    BillingReserveRequest,
    BillingReserveResponse,
    TenantWalletSummariesRequest,
    TenantWalletSummariesResponse,
    TenantWalletSummary,
)
from common.schemas.catalog import DeploymentRate
from common.schemas.identity import TenantRegistered
from common.schemas.responses import UniformResponseSchema
from common.schemas.tasks import InferenceTaskFailed, InferenceTaskSucceeded
from fastapi import APIRouter, Depends, Query

from app.dependencies.services import billing_service
from app.schemas.billing import (
    BalanceResponse,
    CreditRequest,
    LedgerResponse,
    RateUpdate,
)
from src.services.billing import BillingService

router = APIRouter()


@router.post("/events/tenant-registered", response_model=UniformResponseSchema[None])
@wrap_response
async def tenant_registered(
    event: TenantRegistered,
    service: Annotated[BillingService, Depends(billing_service)],
) -> None:
    await service.tenant_registered(event)


@router.post("/reserve", response_model=UniformResponseSchema[BillingReserveResponse])
@wrap_response
async def reserve(
    request: BillingReserveRequest,
    service: Annotated[BillingService, Depends(billing_service)],
) -> BillingReserveResponse:
    return await service.reserve(request)


@router.post("/events/task-succeeded", response_model=UniformResponseSchema[None])
@wrap_response
async def task_succeeded(
    event: InferenceTaskSucceeded,
    service: Annotated[BillingService, Depends(billing_service)],
) -> None:
    await service.consume(event)


@router.post("/events/task-failed", response_model=UniformResponseSchema[None])
@wrap_response
async def task_failed(
    event: InferenceTaskFailed,
    service: Annotated[BillingService, Depends(billing_service)],
) -> None:
    await service.consume(event)


@router.get("/rates", response_model=UniformResponseSchema[list[DeploymentRate]])
@wrap_response
async def rates(
    service: Annotated[BillingService, Depends(billing_service)],
) -> list[DeploymentRate]:
    result = [
        DeploymentRate(
            schema_version="v1",
            deployment_id=row.deployment_id,
            input_eur_per_million=row.input_eur_per_million,
            output_eur_per_million=row.output_eur_per_million,
            updated_at=row.updated_at,
        )
        for row in await service.rates()
    ]
    return result


@router.put("/rates/{deployment_id}", response_model=UniformResponseSchema[None])
@wrap_response
async def set_rate(
    deployment_id: UUID,
    request: RateUpdate,
    service: Annotated[BillingService, Depends(billing_service)],
) -> None:
    await service.set_rate(
        deployment_id, request.input_eur_per_million, request.output_eur_per_million
    )


@router.get(
    "/tenants/{tenant_id}/balance",
    response_model=UniformResponseSchema[BalanceResponse],
)
@wrap_response
async def balance(
    tenant_id: UUID,
    service: Annotated[BillingService, Depends(billing_service)],
) -> BalanceResponse:
    wallet = await service.balance(tenant_id)
    result = BalanceResponse(
        tenant_id=tenant_id,
        available_eur=wallet.available_eur,
        reserved_eur=wallet.reserved_eur,
        updated_at=wallet.updated_at,
    )
    return result


@router.post(
    "/tenant-wallet-summaries",
    response_model=UniformResponseSchema[TenantWalletSummariesResponse],
)
@wrap_response
async def tenant_wallet_summaries(
    payload: TenantWalletSummariesRequest,
    service: Annotated[BillingService, Depends(billing_service)],
) -> TenantWalletSummariesResponse:
    rows = await service.wallet_summaries(payload.tenant_ids)
    result = TenantWalletSummariesResponse(
        schema_version="v1",
        wallets=[
            TenantWalletSummary(
                schema_version="v1",
                tenant_id=row.tenant_id,
                available_eur=row.available_eur,
                reserved_eur=row.reserved_eur,
            )
            for row in rows
        ],
    )
    return result


@router.get(
    "/tenants/{tenant_id}/ledger",
    response_model=UniformResponseSchema[list[LedgerResponse]],
)
@wrap_response
async def ledger(
    tenant_id: UUID,
    service: Annotated[BillingService, Depends(billing_service)],
    offset: Annotated[int, Query(ge=0)],
    limit: Annotated[int, Query(gt=0)],
    expenses_only: bool = False,
) -> list[LedgerResponse]:
    rows = await service.ledger(tenant_id, offset, limit, expenses_only)
    result = [
        LedgerResponse(
            id=row.id,
            task_id=row.task_id,
            kind=row.kind.value,
            amount_eur=row.amount_eur,
            created_at=row.created_at,
        )
        for row in rows
    ]
    return result


@router.post("/tenants/{tenant_id}/credits", response_model=UniformResponseSchema[None])
@wrap_response
async def credit(
    tenant_id: UUID,
    request: CreditRequest,
    service: Annotated[BillingService, Depends(billing_service)],
) -> None:
    await service.credit(tenant_id, request.amount_eur)
