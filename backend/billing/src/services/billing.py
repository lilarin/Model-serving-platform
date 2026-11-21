from datetime import UTC, datetime
from decimal import Decimal
from uuid import UUID, uuid4

from common.enums.billing import (
    BillingFailureCode,
    BillingTransitionStatus,
    ReservationRejectionReason,
    ReservationReleaseReason,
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
from common.schemas.identity import TenantRegistered
from common.schemas.tasks import (
    BillingOutcomeAcknowledged,
    BillingTaskFailed,
    BillingTaskSucceeded,
    InferenceTaskFailed,
    InferenceTaskSucceeded,
)

from src.dataclasses.billing import (
    BillingLedgerEntry,
    BillingRate,
    BillingWallet,
    BillingWalletSummary,
    PublicDeploymentPrice,
)
from src.dataclasses.reservation import BillingReservation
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

    async def tenant_registered(self, event: TenantRegistered) -> None:
        async with self._unit_of_work.transaction() as persistence:
            if not await persistence.inbox.claim(event):
                return
            await persistence.wallets.create_for_tenant(event)

    async def handle_event(
        self,
        event: (
            TenantRegistered
            | InferenceTaskSucceeded
            | InferenceTaskFailed
            | BillingOutcomeAcknowledged
        ),
    ) -> None:
        if isinstance(event, TenantRegistered):
            await self.tenant_registered(event)
        elif isinstance(event, BillingOutcomeAcknowledged):
            async with self._unit_of_work.transaction() as persistence:
                acknowledged = await persistence.outcomes.acknowledge(
                    event.outcome_event_id,
                    event.task_id,
                    event.delivery_generation or event.outcome_event_id,
                    event.acknowledged_at,
                )
                if not acknowledged:
                    raise ReservationNotFound("billing outcome not found")
        else:
            await self.consume(event)

    async def reserve(self, request: BillingReserveRequest) -> BillingReserveResponse:
        now = datetime.now(UTC)
        usage_date = now.date()
        async with self._unit_of_work.transaction() as persistence:
            await persistence.reservations.lock_key(request.task_id)
            wallet = await persistence.wallets.for_update(request.tenant_id)
            if wallet is None:
                raise WalletNotFound("tenant wallet not found")
            existing = await persistence.reservations.for_update(request.task_id)
            if existing is not None:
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

    async def consume(
        self, event: InferenceTaskSucceeded | InferenceTaskFailed
    ) -> None:
        async with self._unit_of_work.transaction() as persistence:
            await persistence.reservations.lock_key(event.task_id)
            await persistence.inbox.claim(event)
            existing_outcome = await persistence.outcomes.for_task(event.task_id)
            if existing_outcome is not None:
                if existing_outcome.source_event_id != event.event_id:
                    raise ReservationConflict(
                        "task outcome was created from a different event"
                    )
                if isinstance(event, InferenceTaskSucceeded):
                    matches_success = (
                        isinstance(existing_outcome, BillingTaskSucceeded)
                        and existing_outcome.tenant_id == event.tenant_id
                        and existing_outcome.input_tokens == event.input_tokens
                        and existing_outcome.output_tokens == event.output_tokens
                        and existing_outcome.completed_at == event.completed_at
                    )
                    matches_billing_failure = (
                        isinstance(existing_outcome, BillingTaskFailed)
                        and existing_outcome.tenant_id == event.tenant_id
                        and existing_outcome.failure_code
                        == BillingFailureCode.USAGE_EXCEEDS_RESERVATION
                        and existing_outcome.input_tokens == event.input_tokens
                        and existing_outcome.output_tokens == event.output_tokens
                        and existing_outcome.failed_at == event.completed_at
                    )
                    if not (matches_success or matches_billing_failure):
                        raise ReservationConflict("task outcome does not match event")
                if isinstance(event, InferenceTaskFailed) and (
                    not isinstance(existing_outcome, BillingTaskFailed)
                    or existing_outcome.tenant_id != event.tenant_id
                    or existing_outcome.failure_code != event.failure_code
                    or existing_outcome.failed_at != event.failed_at
                ):
                    raise ReservationConflict("task outcome does not match event")
                await persistence.outcomes.republish_for_task(
                    event.task_id, datetime.now(UTC)
                )
                return
            reservation = await persistence.reservations.for_update(event.task_id)
            if reservation is None or reservation.tenant_id != event.tenant_id:
                raise ReservationNotFound("reservation not found")

            if isinstance(event, InferenceTaskSucceeded):
                if reservation.terminal_kind == TerminalKind.SETTLED:
                    if (
                        event.input_tokens > reservation.input_tokens
                        or event.output_tokens > reservation.max_output_tokens
                    ):
                        raise UsageExceedsReservation(
                            "actual usage exceeds reservation"
                        )
                    settlement = await persistence.ledger.terminal_entry(
                        event.task_id, event.tenant_id, LedgerKind.SETTLEMENT
                    )
                    if (
                        settlement is None
                        or settlement.input_tokens != event.input_tokens
                        or settlement.output_tokens != event.output_tokens
                        or settlement.amount_eur != reservation.charged_eur
                    ):
                        raise ReservationConflict(
                            "settlement ledger does not match task outcome"
                        )
                    await persistence.outcomes.add(
                        BillingTaskSucceeded(
                            schema_version="v1",
                            event_type="billing.task_succeeded.v1",
                            outcome_type="succeeded",
                            event_id=uuid4(),
                            source_event_id=event.event_id,
                            delivery_generation=uuid4(),
                            task_id=event.task_id,
                            tenant_id=event.tenant_id,
                            deployment_id=reservation.deployment_id,
                            input_tokens=event.input_tokens,
                            output_tokens=event.output_tokens,
                            charged_eur=reservation.charged_eur,
                            trial=reservation.trial,
                            completed_at=event.completed_at,
                        )
                    )
                    return
                if reservation.terminal_kind != TerminalKind.OPEN:
                    raise ReservationConflict(
                        "task outcome conflicts with terminal reservation"
                    )
            elif reservation.terminal_kind == TerminalKind.RELEASED:
                release = await persistence.ledger.terminal_entry(
                    event.task_id, event.tenant_id, LedgerKind.RELEASE
                )
                if release is None or release.amount_eur != reservation.reserved_eur:
                    raise ReservationConflict(
                        "release ledger does not match task outcome"
                    )
                await persistence.outcomes.add(
                    BillingTaskFailed(
                        schema_version="v1",
                        event_type="billing.task_failed.v1",
                        outcome_type="failed",
                        event_id=uuid4(),
                        source_event_id=event.event_id,
                        delivery_generation=uuid4(),
                        task_id=event.task_id,
                        tenant_id=event.tenant_id,
                        deployment_id=reservation.deployment_id,
                        trial=reservation.trial,
                        failure_code=event.failure_code,
                        failed_at=event.failed_at,
                    )
                )
                return
            elif reservation.terminal_kind != TerminalKind.OPEN:
                raise ReservationConflict(
                    "task outcome conflicts with terminal reservation"
                )

            if isinstance(event, InferenceTaskSucceeded):
                try:
                    transition = await self._settle(
                        persistence,
                        BillingSettleRequest(
                            schema_version="v1",
                            task_id=event.task_id,
                            tenant_id=event.tenant_id,
                            input_tokens=event.input_tokens,
                            output_tokens=event.output_tokens,
                        ),
                    )
                except UsageExceedsReservation:
                    await self._release(
                        persistence,
                        BillingReleaseRequest(
                            schema_version="v1",
                            task_id=event.task_id,
                            tenant_id=event.tenant_id,
                            reason=ReservationReleaseReason.TASK_FAILED,
                        ),
                    )
                    await persistence.outcomes.add(
                        BillingTaskFailed(
                            schema_version="v1",
                            event_type="billing.task_failed.v1",
                            outcome_type="failed",
                            event_id=uuid4(),
                            source_event_id=event.event_id,
                            delivery_generation=uuid4(),
                            task_id=event.task_id,
                            tenant_id=event.tenant_id,
                            deployment_id=reservation.deployment_id,
                            input_tokens=event.input_tokens,
                            output_tokens=event.output_tokens,
                            trial=reservation.trial,
                            failure_code=BillingFailureCode.USAGE_EXCEEDS_RESERVATION,
                            failed_at=event.completed_at,
                        )
                    )
                    return
                if transition.status == BillingTransitionStatus.APPLIED:
                    reservation = await persistence.reservations.for_update(
                        event.task_id
                    )
                    if reservation is None or reservation.tenant_id != event.tenant_id:
                        raise ReservationNotFound("reservation not found")
                    await persistence.outcomes.add(
                        BillingTaskSucceeded(
                            schema_version="v1",
                            event_type="billing.task_succeeded.v1",
                            outcome_type="succeeded",
                            event_id=uuid4(),
                            source_event_id=event.event_id,
                            delivery_generation=uuid4(),
                            task_id=event.task_id,
                            tenant_id=event.tenant_id,
                            deployment_id=reservation.deployment_id,
                            input_tokens=event.input_tokens,
                            output_tokens=event.output_tokens,
                            charged_eur=transition.charged_eur,
                            trial=reservation.trial,
                            completed_at=event.completed_at,
                        )
                    )
            else:
                transition = await self._release(
                    persistence,
                    BillingReleaseRequest(
                        schema_version="v1",
                        task_id=event.task_id,
                        tenant_id=event.tenant_id,
                        reason=ReservationReleaseReason.TASK_FAILED,
                    ),
                )
                if transition.status == BillingTransitionStatus.APPLIED:
                    reservation = await persistence.reservations.for_update(
                        event.task_id
                    )
                    if reservation is None or reservation.tenant_id != event.tenant_id:
                        raise ReservationNotFound("reservation not found")
                    await persistence.outcomes.add(
                        BillingTaskFailed(
                            schema_version="v1",
                            event_type="billing.task_failed.v1",
                            outcome_type="failed",
                            event_id=uuid4(),
                            source_event_id=event.event_id,
                            delivery_generation=uuid4(),
                            task_id=event.task_id,
                            tenant_id=event.tenant_id,
                            deployment_id=reservation.deployment_id,
                            trial=reservation.trial,
                            failure_code=event.failure_code,
                            failed_at=event.failed_at,
                        )
                    )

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
        wallet = await self._unit_of_work.wallets.get(tenant_id)
        if wallet is None:
            raise WalletNotFound("tenant wallet not found")
        return wallet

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

    async def rate(self, deployment_id: UUID) -> BillingRate | None:
        return await self._unit_of_work.rates.get(deployment_id)

    async def credit(self, tenant_id: UUID, amount: Decimal) -> BillingWallet:
        now = datetime.now(UTC)
        async with self._unit_of_work.transaction() as persistence:
            wallet = await persistence.wallets.for_update(tenant_id)
            if wallet is None:
                raise WalletNotFound("tenant wallet not found")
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
        await persistence.ledger.add_release(
            request.task_id,
            request.tenant_id,
            reservation.reserved_eur,
            reservation.trial,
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
        if (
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
        await persistence.ledger.add_settlement(
            request,
            charged_eur,
            reservation.reserved_eur,
            released_eur,
            reservation.trial,
            now,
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
