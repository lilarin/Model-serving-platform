from datetime import UTC, datetime
from uuid import UUID

from tortoise.backends.base.client import BaseDBAsyncClient

from models.tasks import AttemptModel, TaskModel, TaskStreamEventModel
from src.enums.task_state import TaskState
from src.exceptions.task_execution import StaleAttemptError
from src.schemas.streaming import PersistedStreamEvent, StreamDelta


class TaskStreamRepository:
    def __init__(self, connection: BaseDBAsyncClient | None = None) -> None:
        self._connection = connection

    async def append_stream_delta(
        self,
        task_id: UUID,
        attempt_id: UUID,
        sequence: int,
        content: str,
    ) -> None:
        now = datetime.now(UTC)
        active_attempt = await (
            AttemptModel.filter(id=attempt_id)
            .select_for_update()
            .using_db(self._connection)
            .first()
        )
        current_task = (
            await TaskModel.filter(id=task_id).using_db(self._connection).first()
        )
        if (
            active_attempt is None
            or active_attempt.task_id != task_id
            or not active_attempt.active
            or current_task is None
            or current_task.state != TaskState.RUNNING
        ):
            raise StaleAttemptError
        await TaskStreamEventModel.create(
            task_id=task_id,
            attempt_id=attempt_id,
            sequence=sequence,
            event_type="delta",
            payload=StreamDelta(kind="delta", content=content).model_dump(mode="json"),
            created_at=now,
            using_db=self._connection,
        )

    async def stream_events(
        self, task_id: UUID, tenant_id: UUID, after: int, limit: int
    ) -> list[PersistedStreamEvent]:
        rows = await (
            TaskStreamEventModel.filter(
                task_id=task_id,
                task__tenant_id=tenant_id,
                sequence__gt=after,
            )
            .order_by("sequence")
            .limit(limit)
            .using_db(self._connection)
        )
        return [
            PersistedStreamEvent.model_validate(
                {"sequence": row.sequence, "event": row.payload}
            )
            for row in rows
        ]
