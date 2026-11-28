from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from datetime import UTC, datetime
from typing import Literal, cast
from uuid import UUID, uuid4

from common.enums.inference import InferenceFailureCode
from common.schemas.tasks import InferenceTaskFailed, InferenceTaskSucceeded
from tortoise.backends.base.client import BaseDBAsyncClient
from tortoise.transactions import in_transaction

from models.audit import AuditEventModel
from models.tasks import (
    AttemptModel,
    OutboxModel,
    TaskFailureModel,
    TaskModel,
    TaskResultModel,
    TaskStreamEventModel,
    WorkerSessionModel,
)
from src.dataclasses.task_status import WorkerTaskRecord
from src.enums.outbox_kind import OutboxKind
from src.enums.task_state import TaskState
from src.exceptions.task_execution import StaleAttemptError
from src.schemas.streaming import StreamCompleted, StreamFailed


class WorkerTaskRepository:
    @asynccontextmanager
    async def _transaction(self) -> AsyncGenerator[BaseDBAsyncClient, None]:
        async with in_transaction() as connection:
            yield connection

    async def claim(
        self, task_id: UUID, worker_id: str, max_attempts: int
    ) -> WorkerTaskRecord | None:
        now = datetime.now(UTC)
        async with self._transaction() as connection:
            task = await (
                TaskModel.filter(id=task_id)
                .using_db(connection)
                .select_for_update()
                .first()
            )
            if task is None:
                return None
            previous_attempt = await (
                AttemptModel.filter(task_id=task.id)
                .using_db(connection)
                .order_by("-attempt_number")
                .first()
            )
            if task.state == TaskState.RUNNING:
                if previous_attempt is None or not previous_attempt.active:
                    return None
                last_delta = await (
                    TaskStreamEventModel.filter(
                        task_id=task.id,
                        event_type="delta",
                    )
                    .using_db(connection)
                    .order_by("-sequence")
                    .first()
                )
                previous_attempt.active = False
                await previous_attempt.save(
                    using_db=connection, update_fields=["active"]
                )
                if last_delta is not None or (
                    previous_attempt.attempt_number >= max_attempts
                ):
                    await self._record_failure(
                        connection,
                        task,
                        previous_attempt,
                        InferenceFailureCode.ATTEMPTS_EXHAUSTED,
                        (
                            "worker stopped after streaming output began"
                            if last_delta is not None
                            else "worker stopped after maximum attempts"
                        ),
                        task.input_payload.get("stream") is True,
                        last_delta.sequence + 1 if last_delta is not None else 0,
                        now,
                    )
                    return None
                task.state = TaskState.QUEUED
                await task.save(using_db=connection, update_fields=["state"])
            elif task.state != TaskState.QUEUED:
                return None
            worker = (
                await WorkerSessionModel.filter(worker_id=worker_id)
                .using_db(connection)
                .first()
            )
            if worker is None:
                worker = await WorkerSessionModel.create(
                    id=uuid4(),
                    worker_id=worker_id,
                    state="ready",
                    created_at=now,
                    last_seen_at=now,
                    using_db=connection,
                )
            attempt_number = (
                previous_attempt.attempt_number if previous_attempt is not None else 0
            ) + 1
            attempt_id = uuid4()
            await AttemptModel.create(
                id=attempt_id,
                task_id=task.id,
                worker_session_id=worker.id,
                attempt_number=attempt_number,
                active=True,
                using_db=connection,
            )
            task.state = TaskState.RUNNING
            await task.save(using_db=connection, update_fields=["state"])
            worker.last_seen_at = now
            await worker.save(using_db=connection, update_fields=["last_seen_at"])
            return WorkerTaskRecord(
                task_id=task.id,
                attempt_id=attempt_id,
                attempt_number=attempt_number,
                snapshot=dict(task.snapshot) if task.snapshot is not None else None,
                input_payload=dict(task.input_payload),
                generation_payload=dict(task.generation_payload),
            )

    async def finish(
        self,
        task_id: UUID,
        attempt_id: UUID,
        text: str,
        input_tokens: int,
        output_tokens: int,
        streaming: bool,
        stream_sequence: int,
    ) -> None:
        now = datetime.now(UTC)
        async with self._transaction() as connection:
            task, current_attempt = await self._lock_active_attempt(
                connection, task_id, attempt_id
            )
            current_attempt.active = False
            await current_attempt.save(using_db=connection, update_fields=["active"])
            task.state = TaskState.SUCCEEDED
            await task.save(using_db=connection, update_fields=["state"])
            await TaskResultModel.create(
                task_id=task.id,
                text=text,
                input_tokens=input_tokens,
                output_tokens=output_tokens,
                completed_at=now,
                using_db=connection,
            )
            await AuditEventModel.create(
                id=uuid4(),
                tenant_id=task.tenant_id,
                actor_user_id=None,
                event_type="task_completed",
                aggregate_id=task.id,
                metadata_payload={"state": TaskState.SUCCEEDED.value},
                created_at=now,
                using_db=connection,
            )
            if streaming:
                await TaskStreamEventModel.create(
                    task_id=task.id,
                    attempt_id=current_attempt.id,
                    sequence=stream_sequence,
                    event_type="completed",
                    payload=StreamCompleted(
                        kind="completed",
                        input_tokens=input_tokens,
                        output_tokens=output_tokens,
                    ).model_dump(mode="json"),
                    created_at=now,
                    using_db=connection,
                )
            await OutboxModel.create(
                id=uuid4(),
                aggregate_id=task.id,
                event_type=OutboxKind.TASK_SUCCEEDED,
                payload=InferenceTaskSucceeded(
                    schema_version="v1",
                    event_type=cast(
                        Literal["inference.task_succeeded.v1"],
                        OutboxKind.TASK_SUCCEEDED,
                    ),
                    event_id=uuid4(),
                    task_id=task.id,
                    tenant_id=task.tenant_id,
                    input_tokens=input_tokens,
                    output_tokens=output_tokens,
                    completed_at=now,
                ).model_dump_json(),
                created_at=now,
                published_at=None,
                attempt=0,
                using_db=connection,
            )

    async def _lock_active_attempt(
        self,
        connection: BaseDBAsyncClient,
        task_id: UUID,
        attempt_id: UUID,
    ) -> tuple[TaskModel, AttemptModel]:
        current_task = await (
            TaskModel.filter(id=task_id)
            .using_db(connection)
            .select_for_update()
            .first()
        )
        if current_task is None or current_task.state != TaskState.RUNNING:
            raise StaleAttemptError
        current_attempt = await (
            AttemptModel.filter(
                id=attempt_id,
                task_id=task_id,
                active=True,
            )
            .using_db(connection)
            .select_for_update()
            .first()
        )
        if current_attempt is None:
            raise StaleAttemptError
        return current_task, current_attempt

    async def _record_failure(
        self,
        connection: BaseDBAsyncClient,
        task: TaskModel,
        attempt: AttemptModel,
        code: InferenceFailureCode,
        message: str,
        streaming: bool,
        stream_sequence: int,
        now: datetime,
    ) -> None:
        attempt.active = False
        await attempt.save(using_db=connection, update_fields=["active"])
        task.state = TaskState.FAILED
        await task.save(using_db=connection, update_fields=["state"])
        await TaskFailureModel.create(
            task_id=task.id,
            code=code.value,
            message=message,
            completed_at=now,
            using_db=connection,
        )
        await AuditEventModel.create(
            id=uuid4(),
            tenant_id=task.tenant_id,
            actor_user_id=None,
            event_type="task_completed",
            aggregate_id=task.id,
            metadata_payload={"state": TaskState.FAILED.value},
            created_at=now,
            using_db=connection,
        )
        if streaming:
            await TaskStreamEventModel.create(
                task_id=task.id,
                attempt_id=attempt.id,
                sequence=stream_sequence,
                event_type="failed",
                payload=StreamFailed(
                    kind="failed", code=code.value, message=message
                ).model_dump(mode="json"),
                created_at=now,
                using_db=connection,
            )
        await OutboxModel.create(
            id=uuid4(),
            aggregate_id=task.id,
            event_type=OutboxKind.TASK_FAILED,
            payload=InferenceTaskFailed(
                schema_version="v1",
                event_type=cast(
                    Literal["inference.task_failed.v1"], OutboxKind.TASK_FAILED
                ),
                event_id=uuid4(),
                task_id=task.id,
                tenant_id=task.tenant_id,
                failure_code=code,
                failed_at=now,
            ).model_dump_json(),
            created_at=now,
            published_at=None,
            attempt=0,
            using_db=connection,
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
        retryable = code in (
            InferenceFailureCode.ENGINE_UNAVAILABLE,
            InferenceFailureCode.INFERENCE_TIMEOUT,
        )
        async with self._transaction() as connection:
            current_task, current_attempt = await self._lock_active_attempt(
                connection, task_id, attempt_id
            )
            if (
                retryable
                and attempt_number < max_attempts
                and (not streaming or stream_sequence == 0)
            ):
                current_attempt.active = False
                await current_attempt.save(
                    using_db=connection, update_fields=["active"]
                )
                current_task.state = TaskState.QUEUED
                await current_task.save(using_db=connection, update_fields=["state"])
                return True
            await self._record_failure(
                connection,
                current_task,
                current_attempt,
                code,
                message,
                streaming,
                stream_sequence,
                datetime.now(UTC),
            )
            return False
