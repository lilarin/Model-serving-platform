from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from datetime import UTC, datetime
from decimal import Decimal
from typing import cast
from uuid import UUID, uuid4

from common.enums.billing import ReservationOperation
from tortoise.backends.base.client import BaseDBAsyncClient
from tortoise.exceptions import IntegrityError
from tortoise.transactions import in_transaction

from models.audit import AuditEventModel
from models.tasks import (
    AttemptModel,
    OutboxModel,
    TaskFailureModel,
    TaskModel,
    TaskResultModel,
    WorkerSessionModel,
)
from models.usage import UsageProjectionModel
from src.dataclasses.task_status import (
    OwnedTaskFailure,
    OwnedTaskResult,
    OwnedTaskStatus,
    TaskHistoryRecord,
    TrialTaskRecord,
)
from src.enums.outbox_kind import OutboxKind
from src.enums.task_state import TaskState
from src.exceptions.idempotency import IdempotencyConflict
from src.schemas.task_status import PersistedTaskRecord


class TaskRepository:
    def __init__(self, connection: BaseDBAsyncClient | None = None) -> None:
        self._connection = connection

    @asynccontextmanager
    async def _transaction(self) -> AsyncGenerator[BaseDBAsyncClient, None]:
        async with in_transaction() as connection:
            yield connection

    async def create_intent(
        self,
        task_id: UUID,
        tenant_id: UUID,
        snapshot: dict[str, object],
        request_data: dict[str, object],
        input_tokens: int,
        idempotency_key: str,
        operation: ReservationOperation,
    ) -> tuple[PersistedTaskRecord, bool]:
        now = datetime.now(UTC)
        deployment_id = UUID(str(snapshot["deployment_id"]))
        async with self._transaction() as connection:
            existing = (
                await TaskModel.filter(
                    tenant_id=tenant_id,
                    idempotency_key=idempotency_key,
                )
                .using_db(connection)
                .first()
            )
            if existing is not None:
                self._ensure_same_request(existing, snapshot, request_data)
                return self._record(existing), False

            task = TaskModel(
                id=task_id,
                tenant_id=tenant_id,
                deployment_id=deployment_id,
                deployment_revision_id=UUID(str(snapshot["deployment_revision_id"])),
                model_version_id=UUID(str(snapshot["model_version_id"])),
                snapshot=snapshot,
                idempotency_key=idempotency_key,
                billing_operation=operation.value,
                input_payload=request_data["input"],
                generation_payload=request_data["generation"],
                adapter_payload=request_data["adapter"],
                state=TaskState.AWAITING_RESERVATION,
                input_tokens=input_tokens,
                created_at=now,
            )
            try:
                async with in_transaction() as savepoint:
                    await UsageProjectionModel.create(
                        task_id=task_id,
                        tenant_id=tenant_id,
                        deployment_id=task.deployment_id,
                        deployment_name=cast(str, snapshot["deployment_name"]),
                        accepted_at=now,
                        is_trial=operation == ReservationOperation.TRIAL,
                        charged_eur=Decimal(0),
                        input_tokens=input_tokens,
                        output_tokens=0,
                        using_db=savepoint,
                    )
                    await task.save(using_db=savepoint, force_create=True)
                    await AuditEventModel.create(
                        id=uuid4(),
                        tenant_id=tenant_id,
                        actor_user_id=None,
                        event_type="task_created",
                        aggregate_id=task_id,
                        metadata_payload={"deployment_id": str(task.deployment_id)},
                        created_at=now,
                        using_db=savepoint,
                    )
                    await OutboxModel.create(
                        id=uuid4(),
                        aggregate_id=task_id,
                        event_type=OutboxKind.RESERVATION_INTENT,
                        payload=f'{{"operation":"{operation.value}"}}',
                        created_at=now,
                        published_at=None,
                        attempt=0,
                        using_db=savepoint,
                    )
            except IntegrityError:
                existing = (
                    await TaskModel.filter(
                        tenant_id=tenant_id,
                        idempotency_key=idempotency_key,
                    )
                    .using_db(connection)
                    .first()
                )
                if existing is None:
                    raise
                self._ensure_same_request(existing, snapshot, request_data)
                return self._record(existing), False
            return self._record(task), True

    @staticmethod
    def _record(task: TaskModel) -> PersistedTaskRecord:
        return PersistedTaskRecord(
            id=task.id,
            state=TaskState(task.state),
            created_at=task.created_at,
        )

    @staticmethod
    def _ensure_same_request(
        task: TaskModel,
        snapshot: dict[str, object],
        request_data: dict[str, object],
    ) -> None:
        if (
            task.deployment_id != UUID(str(snapshot["deployment_id"]))
            or task.input_payload != request_data["input"]
            or task.generation_payload != request_data["generation"]
            or task.adapter_payload != request_data["adapter"]
            or task.billing_operation != request_data["billing_operation"]
        ):
            raise IdempotencyConflict

    async def get_idempotent(
        self,
        tenant_id: UUID,
        deployment_id: UUID,
        request_data: dict[str, object],
        idempotency_key: str,
    ) -> PersistedTaskRecord | None:
        task = (
            await TaskModel.filter(
                tenant_id=tenant_id,
                idempotency_key=idempotency_key,
            )
            .using_db(self._connection)
            .first()
        )
        if task is None:
            return None
        if (
            task.deployment_id != deployment_id
            or task.input_payload != request_data["input"]
            or task.generation_payload != request_data["generation"]
            or task.adapter_payload != request_data["adapter"]
            or task.billing_operation != request_data["billing_operation"]
        ):
            raise IdempotencyConflict
        return self._record(task)

    async def get_owned(self, task_id: UUID, tenant_id: UUID) -> OwnedTaskStatus:
        task = (
            await TaskModel.filter(
                id=task_id,
                tenant_id=tenant_id,
            )
            .using_db(self._connection)
            .first()
        )
        if task is None:
            raise LookupError(str(task_id))
        attempt = (
            await AttemptModel.filter(
                task_id=task_id,
                active=True,
            )
            .using_db(self._connection)
            .first()
        )
        worker = (
            await WorkerSessionModel.filter(id=attempt.worker_session_id)
            .using_db(self._connection)
            .first()
            if attempt is not None
            else None
        )
        result = (
            await TaskResultModel.filter(task_id=task_id)
            .using_db(self._connection)
            .first()
        )
        failure = (
            await TaskFailureModel.filter(task_id=task_id)
            .using_db(self._connection)
            .first()
        )
        return OwnedTaskStatus(
            task_id=task.id,
            deployment_id=task.deployment_id,
            state=TaskState(task.state),
            attempt=attempt.attempt_number if attempt is not None else None,
            worker_id=worker.worker_id if worker is not None else None,
            result=(
                OwnedTaskResult(
                    text=result.text,
                    input_tokens=result.input_tokens,
                    output_tokens=result.output_tokens,
                    completed_at=result.completed_at,
                )
                if result is not None
                else None
            ),
            failure=(
                OwnedTaskFailure(
                    code=failure.code,
                    message=failure.message,
                    completed_at=failure.completed_at,
                )
                if failure is not None
                else None
            ),
        )

    async def get_trial_owned(self, task_id: UUID, tenant_id: UUID) -> TrialTaskRecord:
        task = (
            await TaskModel.filter(
                id=task_id,
                tenant_id=tenant_id,
                billing_operation=ReservationOperation.TRIAL.value,
            )
            .using_db(self._connection)
            .first()
        )
        if task is None:
            raise LookupError(str(task_id))
        attempt = (
            await AttemptModel.filter(
                task_id=task_id,
                active=True,
            )
            .using_db(self._connection)
            .first()
        )
        worker = (
            await WorkerSessionModel.filter(id=attempt.worker_session_id)
            .using_db(self._connection)
            .first()
            if attempt is not None
            else None
        )
        result = (
            await TaskResultModel.filter(task_id=task_id)
            .using_db(self._connection)
            .first()
        )
        failure = (
            await TaskFailureModel.filter(task_id=task_id)
            .using_db(self._connection)
            .first()
        )
        snapshot = task.snapshot
        if snapshot is None or not isinstance(snapshot.get("deployment_name"), str):
            raise RuntimeError("trial task has no deployment snapshot")
        return TrialTaskRecord(
            task_id=task.id,
            deployment_id=task.deployment_id,
            deployment_name=cast(str, snapshot["deployment_name"]),
            accepted_at=task.created_at,
            input_payload=dict(task.input_payload),
            state=TaskState(task.state),
            input_tokens=task.input_tokens,
            output=result.text if result is not None else None,
            output_tokens=result.output_tokens if result is not None else None,
            completed_at=result.completed_at if result is not None else None,
            failure=(
                OwnedTaskFailure(
                    code=failure.code,
                    message=failure.message,
                    completed_at=failure.completed_at,
                )
                if failure is not None
                else None
            ),
            attempt=attempt.attempt_number if attempt is not None else None,
            worker_id=worker.worker_id if worker is not None else None,
        )

    async def list_owned(
        self, tenant_id: UUID, page: int, limit: int
    ) -> tuple[list[TaskHistoryRecord], int]:
        tasks_query = TaskModel.filter(tenant_id=tenant_id).using_db(self._connection)
        count = await tasks_query.count()
        tasks = (
            await tasks_query.order_by("-created_at", "-id")
            .offset((page - 1) * limit)
            .limit(limit)
        )
        task_ids = [task.id for task in tasks]
        results = await TaskResultModel.filter(task_id__in=task_ids).using_db(
            self._connection
        )
        failures = await TaskFailureModel.filter(task_id__in=task_ids).using_db(
            self._connection
        )
        attempts = await AttemptModel.filter(
            task_id__in=task_ids,
            active=True,
        ).using_db(self._connection)
        worker_ids = {attempt.worker_session_id for attempt in attempts}
        workers = await WorkerSessionModel.filter(id__in=worker_ids).using_db(
            self._connection
        )
        result_by_task = {result.task_id: result for result in results}
        failure_by_task = {failure.task_id: failure for failure in failures}
        attempt_by_task = {attempt.task_id: attempt for attempt in attempts}
        worker_by_id = {worker.id: worker for worker in workers}

        history: list[TaskHistoryRecord] = []
        for task in tasks:
            result = result_by_task.get(task.id)
            failure = failure_by_task.get(task.id)
            attempt = attempt_by_task.get(task.id)
            worker = (
                worker_by_id.get(attempt.worker_session_id)
                if attempt is not None
                else None
            )
            history.append(
                TaskHistoryRecord(
                    task_id=task.id,
                    accepted_at=task.created_at,
                    deployment_revision_id=task.deployment_revision_id,
                    model_version_id=task.model_version_id,
                    adapter=dict(task.adapter_payload),
                    state=TaskState(task.state),
                    attempt=attempt.attempt_number if attempt is not None else None,
                    worker_id=worker.worker_id if worker is not None else None,
                    result=(
                        OwnedTaskResult(
                            text=result.text,
                            input_tokens=result.input_tokens,
                            output_tokens=result.output_tokens,
                            completed_at=result.completed_at,
                        )
                        if result is not None
                        else None
                    ),
                    failure=(
                        OwnedTaskFailure(
                            code=failure.code,
                            message=failure.message,
                            completed_at=failure.completed_at,
                        )
                        if failure is not None
                        else None
                    ),
                )
            )
        return history, count
