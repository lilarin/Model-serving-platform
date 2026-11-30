from uuid import UUID

from common.enums.billing import ReservationOperation

from src.dataclasses.task_status import OwnedTaskStatus
from src.repositories.unit_of_work_factory import PostgresInferenceUnitOfWorkFactory
from src.schemas.streaming import PersistedStreamEvent
from src.schemas.task_status import PersistedTaskRecord


class InferenceOperations:
    def __init__(self, unit_of_work: PostgresInferenceUnitOfWorkFactory) -> None:
        self._unit_of_work = unit_of_work

    async def get_idempotent_task(
        self,
        tenant_id: UUID,
        deployment_id: UUID,
        request_data: dict[str, object],
        idempotency_key: str,
    ) -> PersistedTaskRecord | None:
        async with self._unit_of_work() as unit_of_work:
            return await unit_of_work.tasks.get_idempotent(
                tenant_id, deployment_id, request_data, idempotency_key
            )

    async def get_task_status(self, task_id: UUID, tenant_id: UUID) -> OwnedTaskStatus:
        async with self._unit_of_work() as unit_of_work:
            return await unit_of_work.tasks.get_owned(task_id, tenant_id)

    async def task_stream_events(
        self, task_id: UUID, tenant_id: UUID, after: int, limit: int
    ) -> list[PersistedStreamEvent]:
        async with self._unit_of_work() as unit_of_work:
            return await unit_of_work.streams.stream_events(
                task_id, tenant_id, after, limit
            )

    async def create_task_intent(
        self,
        task_id: UUID,
        tenant_id: UUID,
        snapshot: dict[str, object],
        request_data: dict[str, object],
        input_tokens: int,
        idempotency_key: str,
        operation: ReservationOperation,
    ) -> tuple[PersistedTaskRecord, bool]:
        async with self._unit_of_work() as unit_of_work:
            return await unit_of_work.tasks.create_intent(
                task_id,
                tenant_id,
                snapshot,
                request_data,
                input_tokens,
                idempotency_key,
                operation,
            )
