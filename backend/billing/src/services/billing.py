from datetime import UTC, date, datetime, time, timedelta
from decimal import Decimal
from uuid import UUID

from common.enums.billing import (
    BillingTransitionStatus,
    ReservationRejectionReason,
)
from common.schemas.billing import (
    BillableReservation,
    BillableReserveRequest,
    BillingReleaseRequest,
    BillingReleaseResponse,
    BillingReserveRequest,
    BillingReserveResponse,
    BillingSettleRequest,
    BillingSettleResponse,
    ReservationRejected,
    TrialReservation,
    TrialReserveRequest,
)
from common.schemas.catalog import DeploymentReference

from src.dataclasses.billing import (
    BillingLedgerEntry,
    BillingRate,
    BillingWallet,
    BillingWalletSummary,
    PublicDeploymentPrice,
)
from src.dataclasses.reservation import BillingReservation
from src.dataclasses.usage import BillingUsageRequest
from src.enums.ledger import LedgerKind
from src.enums.reservation import TerminalKind
from src.exceptions.billing import (
    ReservationConflict,
    ReservationNotFound,
    UsageExceedsReservation,
    WalletNotFound,
)
from src.repositories.billing_unit_of_work import PostgresBillingUnitOfWork
from src.services.pricing import calculate_charge


class BillingService:
    def __init__(
        self, unit_of_work: PostgresBillingUnitOfWork, daily_limit: int
    ) -> None:
        self._unit_of_work = unit_of_work
        self._daily_limit = daily_limit

    async def reserve(self, request: BillingReserveRequest) -> BillingReserveResponse:
        now = datetime.now(UTC)
        usage_date = now.date()
        async with self._unit_of_work.transaction() as persistence:
            await persistence.reservations.lock_key(request.task_id)
            wallet = await persistence.wallets.ensure_for_update(
                request.tenant_id, now
            )
            existing = await persistence.reservations.for_update(request.task_id)
            if existing is not None:
                if existing.terminal_kind == TerminalKind.SETTLED:
                    raise ReservationConflict("task reservation is already settled")
                if existing.terminal_kind == TerminalKind.RELEASED:
                    raise ReservationConflict("task reservation is already released")
                self._validate_idempotent_reservation(existing, request)
                return self._reservation_response(existing)

            if isinstance(request, TrialReserveRequest):
                trial_day = await persistence.trial_quota.for_update(
                    request.tenant_id, usage_date
                )
                if trial_day.request_count >= self._daily_limit:
                    return ReservationRejected(
                        schema_version="v1",
                        kind="rejected",
                        operation=request.operation,
                        task_id=request.task_id,
                        reason=ReservationRejectionReason.DAILY_TRIAL_LIMIT_REACHED,
                    )
                reserved_eur = Decimal(0)
                input_rate = Decimal(0)
                output_rate = Decimal(0)
            else:
                rate = await persistence.rates.get(request.deployment_id)
                if rate is None:
                    return ReservationRejected(
                        schema_version="v1",
                        kind="rejected",
                        operation=request.operation,
                        task_id=request.task_id,
                        reason=ReservationRejectionReason.DEPLOYMENT_RATE_NOT_CONFIGURED,
                    )
                reserved_eur = calculate_charge(
                    request.input_tokens,
                    request.max_output_tokens,
                    rate.input_eur_per_million,
                    rate.output_eur_per_million,
                )
                if wallet.available_eur < reserved_eur:
                    return ReservationRejected(
                        schema_version="v1",
                        kind="rejected",
                        operation=request.operation,
                        task_id=request.task_id,
                        reason=ReservationRejectionReason.INSUFFICIENT_BALANCE,
                    )
                input_rate = rate.input_eur_per_million
                output_rate = rate.output_eur_per_million

            if isinstance(request, TrialReserveRequest):
                await persistence.trial_quota.increment(request.tenant_id, usage_date)
            else:
                await persistence.wallets.reserve(request.tenant_id, reserved_eur, now)
                await persistence.ledger.add_reservation(request, reserved_eur, now)
            await persistence.reservations.create(
                request, usage_date, reserved_eur, input_rate, output_rate, now
            )
            await persistence.usage.create(
                request.task_id,
                request.tenant_id,
                request.deployment_id,
                request.deployment_name,
                request.accepted_at,
                request.input_tokens,
                isinstance(request, TrialReserveRequest),
            )
            if isinstance(request, TrialReserveRequest):
                return TrialReservation(
                    schema_version="v1",
                    kind="trial_reserved",
                    task_id=request.task_id,
                    tenant_id=request.tenant_id,
                    usage_date=usage_date,
                    daily_request_limit=self._daily_limit,
                )
            return BillableReservation(
                schema_version="v1",
                kind="billable_reserved",
                task_id=request.task_id,
                tenant_id=request.tenant_id,
                reserved_eur=reserved_eur,
                input_rate_eur_per_million=input_rate,
                output_rate_eur_per_million=output_rate,
            )

    async def settle(self, request: BillingSettleRequest) -> BillingSettleResponse:
        async with self._unit_of_work.transaction() as persistence:
            await persistence.reservations.lock_key(request.task_id)
            reservation = await persistence.reservations.for_update(request.task_id)
            if reservation is None or reservation.tenant_id != request.tenant_id:
                raise ReservationNotFound("reservation not found")
            if reservation.terminal_kind == TerminalKind.SETTLED:
                entry = (
                    await persistence.usage.get(request.task_id, request.tenant_id)
                    if reservation.trial
                    else await persistence.ledger.terminal_entry(
                        request.task_id, request.tenant_id, LedgerKind.SETTLEMENT
                    )
                )
                if (
                    entry is None
                    or entry.input_tokens != request.input_tokens
                    or entry.output_tokens != request.output_tokens
                ):
                    raise ReservationConflict(
                        "task was already settled with different usage"
                    )
            elif reservation.terminal_kind != TerminalKind.OPEN:
                raise ReservationConflict("task reservation is already released")
            return await self._settle(persistence, request)

    async def release(self, request: BillingReleaseRequest) -> BillingReleaseResponse:
        async with self._unit_of_work.transaction() as persistence:
            await persistence.reservations.lock_key(request.task_id)
            result = await self._release(persistence, request)
            if result.status == BillingTransitionStatus.APPLIED:
                await persistence.usage.fail(
                    request.task_id,
                    request.tenant_id,
                    request.completed_at or datetime.now(UTC),
                )
            return result

    async def set_rate(
        self,
        deployment_id: UUID,
        input_rate: Decimal,
        output_rate: Decimal,
    ) -> BillingRate:
        now = datetime.now(UTC)
        async with self._unit_of_work.transaction() as persistence:
            await persistence.rates.set(deployment_id, input_rate, output_rate, now)
        return BillingRate(deployment_id, input_rate, output_rate, now)

    async def rates(self) -> list[BillingRate]:
        return await self._unit_of_work.rates.list()

    async def public_prices(
        self, deployments: list[DeploymentReference]
    ) -> list[PublicDeploymentPrice]:
        rates = {
            rate.deployment_id: rate for rate in await self._unit_of_work.rates.list()
        }
        return [
            PublicDeploymentPrice(
                deployment_id=deployment.deployment_id,
                deployment_name=deployment.name,
                input_eur_per_million=rate.input_eur_per_million,
                output_eur_per_million=rate.output_eur_per_million,
            )
            for deployment in deployments
            if (rate := rates.get(deployment.deployment_id)) is not None
        ]

    async def balance(self, tenant_id: UUID) -> BillingWallet:
        return await self._unit_of_work.wallets.ensure(tenant_id, datetime.now(UTC))

    async def wallet_summaries(
        self, tenant_ids: list[UUID]
    ) -> list[BillingWalletSummary]:
        return await self._unit_of_work.wallets.summaries(tenant_ids)

    async def ledger(
        self, tenant_id: UUID, offset: int, limit: int, expenses_only: bool
    ) -> list[BillingLedgerEntry]:
        return await self._unit_of_work.ledger.list(
            tenant_id, offset, limit, expenses_only
        )

    async def ledger_count(self, tenant_id: UUID, expenses_only: bool) -> int:
        return await self._unit_of_work.ledger.count(tenant_id, expenses_only)

    async def usage_models(self, tenant_id: UUID) -> list[tuple[UUID, str]]:
        return await self._unit_of_work.usage.models(tenant_id)

    async def usage_daily(self, tenant_id: UUID, days: int) -> list[dict[str, object]]:
        end = datetime.now(UTC)
        first_day = end.date() - timedelta(days=days - 1)
        rows = await self._unit_of_work.usage.rows(
            tenant_id,
            datetime.combine(first_day, time.min, UTC),
            end,
            include_trials=True,
        )
        daily: dict[date, dict[str, object]] = {}
        for row in rows:
            day = row.accepted_at.date()
            item = daily.setdefault(
                day,
                {
                    "day": day,
                    "requests": 0,
                    "trial_requests": 0,
                    "charged_eur": Decimal(0),
                },
            )
            item["requests"] = int(item["requests"]) + 1
            item["trial_requests"] = int(item["trial_requests"]) + int(row.trial)
            item["charged_eur"] = Decimal(item["charged_eur"]) + row.charged_eur
        return [
            daily.get(
                first_day + timedelta(days=offset),
                {
                    "day": first_day + timedelta(days=offset),
                    "requests": 0,
                    "trial_requests": 0,
                    "charged_eur": Decimal(0),
                },
            )
            for offset in range(days)
        ]

    async def usage_costs(
        self,
        tenant_id: UUID,
        start_date: date,
        end_date: date,
        deployment_ids: list[UUID],
    ) -> list[dict[str, object]]:
        if end_date < start_date:
            raise ValueError("end_date must be on or after start_date")
        rows = await self._unit_of_work.usage.rows(
            tenant_id,
            datetime.combine(start_date, time.min, UTC),
            datetime.combine(end_date + timedelta(days=1), time.min, UTC),
            deployment_ids,
        )
        grouped: dict[UUID, dict[str, object]] = {}
        for row in rows:
            series = grouped.setdefault(
                row.deployment_id,
                {
                    "deployment_id": row.deployment_id,
                    "deployment_name": row.deployment_name,
                    "days": {},
                },
            )
            day_totals = series["days"]
            assert isinstance(day_totals, dict)
            day = row.accepted_at.date()
            day_totals[day] = Decimal(day_totals.get(day, Decimal(0))) + row.charged_eur
        return [
            {
                "deployment_id": series["deployment_id"],
                "deployment_name": series["deployment_name"],
                "points": [
                    {
                        "day": start_date + timedelta(days=offset),
                        "charged_eur": series["days"].get(
                            start_date + timedelta(days=offset), Decimal(0)
                        ),
                    }
                    for offset in range((end_date - start_date).days + 1)
                ],
            }
            for series in sorted(
                grouped.values(), key=lambda item: str(item["deployment_id"])
            )
        ]

    async def usage_requests(
        self,
        tenant_id: UUID,
        page: int,
        limit: int,
        start_date: date | None,
        end_date: date | None,
        deployment_ids: list[UUID],
        search: str | None,
    ) -> tuple[list[BillingUsageRequest], int]:
        if (start_date is None) != (end_date is None):
            raise ValueError("start_date and end_date must be provided together")
        start = datetime.combine(start_date, time.min, UTC) if start_date else None
        end = (
            datetime.combine(end_date + timedelta(days=1), time.min, UTC)
            if end_date
            else None
        )
        return await self._unit_of_work.usage.requests(
            tenant_id, (page - 1) * limit, limit, start, end, deployment_ids, search
        )

    async def rate(self, deployment_id: UUID) -> BillingRate | None:
        return await self._unit_of_work.rates.get(deployment_id)

    async def credit(self, tenant_id: UUID, amount: Decimal) -> BillingWallet:
        now = datetime.now(UTC)
        async with self._unit_of_work.transaction() as persistence:
            await persistence.wallets.ensure_for_update(tenant_id, now)
            await persistence.wallets.credit(tenant_id, amount, now)
            await persistence.ledger.add_credit(tenant_id, amount, now)
            updated_wallet = await persistence.wallets.get(tenant_id)
            if updated_wallet is None:
                raise WalletNotFound("tenant wallet not found")
            return updated_wallet

    async def _release(
        self,
        persistence: PostgresBillingUnitOfWork,
        request: BillingReleaseRequest,
    ) -> BillingReleaseResponse:
        wallet = await persistence.wallets.for_update(request.tenant_id)
        if wallet is None:
            raise WalletNotFound("tenant wallet not found")
        reservation = await persistence.reservations.for_update(request.task_id)
        if reservation is None or reservation.tenant_id != request.tenant_id:
            raise ReservationNotFound("reservation not found")
        if reservation.terminal_kind != TerminalKind.OPEN:
            return BillingReleaseResponse(
                schema_version="v1",
                task_id=request.task_id,
                status=BillingTransitionStatus.ALREADY_APPLIED,
                released_eur=Decimal(0),
            )
        await persistence.reservations.mark_released(
            request.task_id,
            request.tenant_id,
        )
        now = datetime.now(UTC)
        await persistence.wallets.release(
            request.tenant_id,
            reservation.reserved_eur,
            now,
            reservation.trial,
        )
        if not reservation.trial:
            await persistence.ledger.add_release(
                request.task_id,
                request.tenant_id,
                reservation.reserved_eur,
                now,
            )
        return BillingReleaseResponse(
            schema_version="v1",
            task_id=request.task_id,
            status=BillingTransitionStatus.APPLIED,
            released_eur=reservation.reserved_eur,
        )

    async def _settle(
        self,
        persistence: PostgresBillingUnitOfWork,
        request: BillingSettleRequest,
    ) -> BillingSettleResponse:
        wallet = await persistence.wallets.for_update(request.tenant_id)
        if wallet is None:
            raise WalletNotFound("tenant wallet not found")
        reservation = await persistence.reservations.for_update(request.task_id)
        if reservation is None or reservation.tenant_id != request.tenant_id:
            raise ReservationNotFound("reservation not found")
        if reservation.terminal_kind != TerminalKind.OPEN:
            return BillingSettleResponse(
                schema_version="v1",
                task_id=request.task_id,
                status=BillingTransitionStatus.ALREADY_APPLIED,
                charged_eur=reservation.charged_eur,
                released_eur=Decimal(0),
            )
        if not reservation.trial and (
            request.input_tokens > reservation.input_tokens
            or request.output_tokens > reservation.max_output_tokens
        ):
            raise UsageExceedsReservation("actual usage exceeds reservation")
        charged_eur = (
            Decimal(0)
            if reservation.trial
            else calculate_charge(
                request.input_tokens,
                request.output_tokens,
                reservation.input_rate,
                reservation.output_rate,
            )
        )
        released_eur = (
            Decimal(0) if reservation.trial else reservation.reserved_eur - charged_eur
        )
        now = datetime.now(UTC)
        await persistence.reservations.mark_settled(
            request.task_id,
            request.tenant_id,
            charged_eur,
        )
        await persistence.wallets.settle(
            request.tenant_id,
            reservation.reserved_eur,
            released_eur,
            now,
            reservation.trial,
        )
        if not reservation.trial:
            await persistence.ledger.add_settlement(
                request,
                charged_eur,
                reservation.reserved_eur,
                released_eur,
                now,
            )
        await persistence.usage.settle(
            request.task_id,
            request.tenant_id,
            request.completed_at or now,
            request.input_tokens,
            request.output_tokens,
            charged_eur,
        )
        return BillingSettleResponse(
            schema_version="v1",
            task_id=request.task_id,
            status=BillingTransitionStatus.APPLIED,
            charged_eur=charged_eur,
            released_eur=released_eur,
        )

    def _validate_idempotent_reservation(
        self, existing: BillingReservation, request: BillingReserveRequest
    ) -> None:
        if (
            existing.tenant_id != request.tenant_id
            or existing.deployment_id != request.deployment_id
            or existing.trial != isinstance(request, TrialReserveRequest)
            or (
                isinstance(request, TrialReserveRequest)
                and (existing.input_tokens != 0 or existing.max_output_tokens != 0)
            )
            or (
                isinstance(request, BillableReserveRequest)
                and (
                    existing.input_tokens != request.input_tokens
                    or existing.max_output_tokens != request.max_output_tokens
                )
            )
        ):
            raise ReservationConflict(
                "task id reused with different reservation parameters"
            )

    def _reservation_response(
        self, reservation: BillingReservation
    ) -> BillingReserveResponse:
        if reservation.trial:
            return TrialReservation(
                schema_version="v1",
                kind="trial_reserved",
                task_id=reservation.task_id,
                tenant_id=reservation.tenant_id,
                usage_date=reservation.usage_date,
                daily_request_limit=self._daily_limit,
            )
        return BillableReservation(
            schema_version="v1",
            kind="billable_reserved",
            task_id=reservation.task_id,
            tenant_id=reservation.tenant_id,
            reserved_eur=reservation.reserved_eur,
            input_rate_eur_per_million=reservation.input_rate,
            output_rate_eur_per_million=reservation.output_rate,
        )
