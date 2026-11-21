from datetime import date, datetime
from decimal import Decimal
from uuid import UUID

from common.schemas.billing import (
    BillableReserveRequest,
    BillingReserveRequest,
    TrialReserveRequest,
)
from tortoise.context import require_context

from models.billing import ReservationModel
from src.dataclasses.reservation import BillingReservation
from src.enums.reservation import TerminalKind


class BillingReservationRepository:
    async def lock_key(self, task_id: UUID) -> None:
        connection = require_context().db()
        await connection.execute_query(  # pyright: ignore[reportUnknownMemberType]
            "SELECT pg_advisory_xact_lock(hashtextextended($1, 0))", [str(task_id)]
        )

    async def for_update(self, task_id: UUID) -> BillingReservation | None:
        row = await ReservationModel.select_for_update().get_or_none(task_id=task_id)
        return self._snapshot(row) if row is not None else None

    async def create(
        self,
        request: BillingReserveRequest,
        usage_date: date,
        reserved_eur: Decimal,
        input_rate: Decimal,
        output_rate: Decimal,
        created_at: datetime,
    ) -> None:
        await ReservationModel.create(
            task_id=request.task_id,
            tenant_id=request.tenant_id,
            deployment_id=request.deployment_id,
            input_tokens=(
                request.input_tokens
                if isinstance(request, BillableReserveRequest)
                else 0
            ),
            max_output_tokens=(
                request.max_output_tokens
                if isinstance(request, BillableReserveRequest)
                else 0
            ),
            input_rate=input_rate,
            output_rate=output_rate,
            reserved_eur=reserved_eur,
            trial=isinstance(request, TrialReserveRequest),
            usage_date=usage_date,
            terminal_kind=TerminalKind.OPEN,
            charged_eur=Decimal(0),
            created_at=created_at,
        )

    async def mark_released(self, task_id: UUID, tenant_id: UUID) -> None:
        reservation = await self._locked(task_id, tenant_id)
        reservation.terminal_kind = TerminalKind.RELEASED
        await reservation.save(update_fields=["terminal_kind"])

    async def mark_settled(
        self,
        task_id: UUID,
        tenant_id: UUID,
        charged_eur: Decimal,
    ) -> None:
        reservation = await self._locked(task_id, tenant_id)
        reservation.terminal_kind = TerminalKind.SETTLED
        reservation.charged_eur = charged_eur
        await reservation.save(update_fields=["terminal_kind", "charged_eur"])

    async def _locked(self, task_id: UUID, tenant_id: UUID) -> ReservationModel:
        reservation = await ReservationModel.select_for_update().get_or_none(
            task_id=task_id
        )
        if reservation is None or reservation.tenant_id != tenant_id:
            raise RuntimeError("locked reservation disappeared during transaction")
        return reservation

    @staticmethod
    def _snapshot(row: ReservationModel) -> BillingReservation:
        return BillingReservation(
            task_id=row.task_id,
            tenant_id=row.tenant_id,
            deployment_id=row.deployment_id,
            input_tokens=row.input_tokens,
            max_output_tokens=row.max_output_tokens,
            input_rate=row.input_rate,
            output_rate=row.output_rate,
            reserved_eur=row.reserved_eur,
            trial=row.trial,
            usage_date=row.usage_date,
            terminal_kind=TerminalKind(row.terminal_kind),
            charged_eur=row.charged_eur,
            created_at=row.created_at,
        )
