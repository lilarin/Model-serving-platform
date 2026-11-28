from datetime import UTC, datetime
from uuid import UUID, uuid4

from tortoise.backends.base.client import BaseDBAsyncClient

from models.tasks import OutboxModel, TaskFailureModel, TaskModel
from src.dataclasses.task_status import ReservationIntentRecord
from src.enums.outbox_kind import OutboxKind
from src.enums.task_state import TaskState


class ReservationRepository:
    def __init__(self, connection: BaseDBAsyncClient | None = None) -> None:
        self._connection = connection

    async def reservation_intent(self, task_id: UUID) -> ReservationIntentRecord | None:
        task = await TaskModel.filter(id=task_id).using_db(self._connection).first()
        if task is None:
            return None
        return ReservationIntentRecord(
            id=task.id,
            tenant_id=task.tenant_id,
            deployment_id=task.deployment_id,
            generation_payload=task.generation_payload,
            billing_operation=task.billing_operation,
            input_tokens=task.input_tokens,
            state=TaskState(task.state),
        )

    async def confirm_reservation(
        self, task_id: UUID, event_id: UUID, claim_token: UUID
    ) -> bool:
        event = await (
            OutboxModel.filter(id=event_id)
            .select_for_update()
            .using_db(self._connection)
            .first()
        )
        if event is None or event.claim_token != claim_token:
            return False
        task = await TaskModel.filter(id=task_id).using_db(self._connection).first()
        if task is None or task.state != TaskState.AWAITING_RESERVATION:
            return False
        task.state = TaskState.QUEUED
        await OutboxModel.create(
            id=uuid4(),
            aggregate_id=task_id,
            event_type=OutboxKind.TASK_READY,
            payload="",
            created_at=datetime.now(UTC),
            published_at=None,
            attempt=0,
            using_db=self._connection,
        )
        event.published_at = datetime.now(UTC)
        event.claim_token = None
        event.lease_until = None
        await task.save(using_db=self._connection)
        await event.save(using_db=self._connection)
        return True

    async def reject_reservation(
        self,
        task_id: UUID,
        event_id: UUID,
        claim_token: UUID,
        code: str,
        message: str,
    ) -> bool:
        event = await (
            OutboxModel.filter(id=event_id)
            .select_for_update()
            .using_db(self._connection)
            .first()
        )
        if event is None or event.claim_token != claim_token:
            return False
        task = await TaskModel.filter(id=task_id).using_db(self._connection).first()
        if task is None or task.state != TaskState.AWAITING_RESERVATION:
            return False
        task.state = TaskState.FAILED
        if (
            not await TaskFailureModel.filter(task_id=task_id)
            .using_db(self._connection)
            .exists()
        ):
            await TaskFailureModel.create(
                task_id=task_id,
                code=code,
                message=message,
                completed_at=datetime.now(UTC),
                using_db=self._connection,
            )
        event.published_at = datetime.now(UTC)
        event.claim_token = None
        event.lease_until = None
        await task.save(using_db=self._connection)
        await event.save(using_db=self._connection)
        return True
