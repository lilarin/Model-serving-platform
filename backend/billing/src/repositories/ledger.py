from datetime import datetime
from decimal import Decimal
from uuid import UUID

from common.schemas.billing import (
    BillableReserveRequest,
    BillingReserveRequest,
    BillingSettleRequest,
)
from tortoise.expressions import Q
from tortoise.queryset import QuerySet

from models.billing import LedgerModel, ReservationModel
from src.dataclasses.billing import BillingLedgerEntry
from src.enums.ledger import LedgerKind


class BillingLedgerRepository:
    async def terminal_entry(
        self, task_id: UUID, tenant_id: UUID, kind: LedgerKind
    ) -> BillingLedgerEntry | None:
        row = await LedgerModel.filter(
            task_id=task_id, tenant_id=tenant_id, kind=kind
        ).first()
        return self._snapshot(row) if row is not None else None

    async def list(
        self, tenant_id: UUID, offset: int, limit: int, expenses_only: bool
    ) -> list[BillingLedgerEntry]:
        query = await self._query(tenant_id, expenses_only)
        rows = (
            await query
            .order_by("-created_at", "-id")
            .offset(offset)
            .limit(limit)
        )
        return [self._snapshot(row) for row in rows]

    async def count(self, tenant_id: UUID, expenses_only: bool) -> int:
        return await (await self._query(tenant_id, expenses_only)).count()

    async def add_reservation(
        self,
        request: BillingReserveRequest,
        amount: Decimal,
        created_at: datetime,
    ) -> None:
        await LedgerModel.create(
            tenant_id=request.tenant_id,
            task_id=request.task_id,
            kind=LedgerKind.RESERVATION,
            amount_eur=amount,
            available_delta_eur=-amount,
            reserved_delta_eur=amount,
            input_tokens=(
                request.input_tokens
                if isinstance(request, BillableReserveRequest)
                else 0
            ),
            output_tokens=0,
            created_at=created_at,
        )

    async def add_release(
        self,
        task_id: UUID,
        tenant_id: UUID,
        amount: Decimal,
        created_at: datetime,
    ) -> None:
        await LedgerModel.create(
            tenant_id=tenant_id,
            task_id=task_id,
            kind=LedgerKind.RELEASE,
            amount_eur=amount,
            available_delta_eur=amount,
            reserved_delta_eur=-amount,
            input_tokens=0,
            output_tokens=0,
            created_at=created_at,
        )

    async def add_settlement(
        self,
        request: BillingSettleRequest,
        amount: Decimal,
        reserved_eur: Decimal,
        released_eur: Decimal,
        created_at: datetime,
    ) -> None:
        await LedgerModel.create(
            tenant_id=request.tenant_id,
            task_id=request.task_id,
            kind=LedgerKind.SETTLEMENT,
            amount_eur=amount,
            available_delta_eur=released_eur,
            reserved_delta_eur=-reserved_eur,
            input_tokens=request.input_tokens,
            output_tokens=request.output_tokens,
            created_at=created_at,
        )

    async def add_credit(
        self, tenant_id: UUID, amount: Decimal, created_at: datetime
    ) -> None:
        await LedgerModel.create(
            tenant_id=tenant_id,
            task_id=None,
            kind=LedgerKind.CREDIT,
            amount_eur=amount,
            available_delta_eur=amount,
            reserved_delta_eur=Decimal(0),
            input_tokens=0,
            output_tokens=0,
            created_at=created_at,
        )

    async def _query(
        self, tenant_id: UUID, expenses_only: bool
    ) -> QuerySet[LedgerModel]:
        trial_task_ids = await ReservationModel.filter(
            tenant_id=tenant_id, trial=True
        ).values_list("task_id", flat=True)
        query = LedgerModel.filter(tenant_id=tenant_id)
        if trial_task_ids:
            query = query.filter(
                Q(task_id__isnull=True) | ~Q(task_id__in=trial_task_ids)
            )
        if expenses_only:
            query = query.filter(kind=LedgerKind.SETTLEMENT)
        return query

    @staticmethod
    def _snapshot(row: LedgerModel) -> BillingLedgerEntry:
        return BillingLedgerEntry(
            id=row.id,
            task_id=row.task_id,
            kind=LedgerKind(row.kind),
            amount_eur=row.amount_eur,
            available_delta_eur=row.available_delta_eur,
            reserved_delta_eur=row.reserved_delta_eur,
            input_tokens=row.input_tokens,
            output_tokens=row.output_tokens,
            created_at=row.created_at,
        )
