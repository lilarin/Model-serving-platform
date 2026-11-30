from uuid import UUID

from common.enums.inference import InferenceFailureCode
from common.schemas.tasks import BillingTaskOutcome

from src.dataclasses.task_status import (
    OutboxRecord,
    ReservationIntentRecord,
    WorkerTaskRecord,
)
from src.repositories.unit_of_work_factory import PostgresInferenceUnitOfWorkFactory


class InferenceTaskOperations:
    def __init__(self, unit_of_work: PostgresInferenceUnitOfWorkFactory) -> None:
        self._unit_of_work = unit_of_work

    async def claim_task(
        self, task_id: UUID, worker_id: str, max_attempts: int
    ) -> WorkerTaskRecord | None:
        async with self._unit_of_work() as unit_of_work:
            return await unit_of_work.workers.claim(
                task_id, worker_id, max_attempts
            )

    async def append_stream_delta(
        self, task_id: UUID, attempt_id: UUID, sequence: int, content: str
    ) -> None:
        async with self._unit_of_work() as unit_of_work:
            await unit_of_work.streams.append_stream_delta(
                task_id, attempt_id, sequence, content
            )

    async def finish_task(
        self,
        task_id: UUID,
        attempt_id: UUID,
        text: str,
        input_tokens: int,
        output_tokens: int,
        streaming: bool,
        stream_sequence: int,
    ) -> None:
        async with self._unit_of_work() as unit_of_work:
            await unit_of_work.workers.finish(
                task_id,
                attempt_id,
                text,
                input_tokens,
                output_tokens,
                streaming,
                stream_sequence,
            )

    async def retry_or_fail(
        self,
        task_id: UUID,
        attempt_id: UUID,
        attempt_number: int,
        max_attempts: int,
        code: InferenceFailureCode,
        message: str,
        streaming: bool,
        stream_sequence: int,
    ) -> bool:
        async with self._unit_of_work() as unit_of_work:
            return await unit_of_work.workers.retry_or_fail(
                task_id,
                attempt_id,
                attempt_number,
                max_attempts,
                code,
                message,
                streaming,
                stream_sequence,
            )

    async def reservation_intent(self, task_id: UUID) -> ReservationIntentRecord | None:
        async with self._unit_of_work() as unit_of_work:
            return await unit_of_work.reservations.reservation_intent(task_id)

    async def confirm_reservation(
        self, task_id: UUID, event_id: UUID, claim_token: UUID
    ) -> bool:
        async with self._unit_of_work() as unit_of_work:
            return await unit_of_work.reservations.confirm_reservation(
                task_id, event_id, claim_token
            )

    async def reject_reservation(
        self,
        task_id: UUID,
        event_id: UUID,
        claim_token: UUID,
        code: str,
        message: str,
    ) -> bool:
        async with self._unit_of_work() as unit_of_work:
            return await unit_of_work.reservations.reject_reservation(
                task_id, event_id, claim_token, code, message
            )

    async def claim_outbox(
        self, lease_seconds: int, retry_interval_seconds: int
    ) -> tuple[list[OutboxRecord], list[OutboxRecord]]:
        async with self._unit_of_work() as unit_of_work:
            events = await unit_of_work.outbox.claim_outbox(lease_seconds, limit=1)
            replay_events = await unit_of_work.outbox.claim_unprojected_terminal_outbox(
                retry_interval_seconds, lease_seconds, limit=1
            )
            return events, replay_events

    async def complete_outbox(self, event_id: UUID, claim_token: UUID) -> bool:
        async with self._unit_of_work() as unit_of_work:
            return await unit_of_work.outbox.complete_outbox(event_id, claim_token)

    async def retry_outbox(
        self, event_id: UUID, claim_token: UUID, retry_seconds: int
    ) -> bool:
        async with self._unit_of_work() as unit_of_work:
            return await unit_of_work.outbox.retry_outbox(
                event_id, claim_token, retry_seconds
            )

    async def renew_outbox_claim(
        self,
        event_id: UUID,
        claim_token: UUID,
        lease_seconds: int,
        require_missing_outcome: bool = False,
    ) -> bool:
        async with self._unit_of_work() as unit_of_work:
            return await unit_of_work.outbox.renew_outbox_claim(
                event_id, claim_token, lease_seconds, require_missing_outcome
            )

    async def apply_billing_outcome(self, outcome: BillingTaskOutcome) -> bool:
        async with self._unit_of_work() as unit_of_work:
            return await unit_of_work.usage.apply_outcome(outcome)
