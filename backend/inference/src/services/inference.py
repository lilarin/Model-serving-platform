from uuid import UUID

from common.enums.billing import ReservationOperation
from common.schemas.runtime import DeploymentInferenceSnapshot, ReadyRuntime

from src.dataclasses.task_status import (
    OwnedTaskResult,
    OwnedTaskStatus,
    TaskHistoryRecord,
    TrialTaskRecord,
)
from src.enums.task_state import TaskState
from src.exceptions.idempotency import IdempotencyConflict
from src.integrations.service_clients import CatalogClient
from src.repositories.tasks import TaskRepository
from src.schemas.streaming import PersistedStreamEvent
from src.schemas.task_status import (
    FailedRecord,
    PersistedTaskRecord,
    QueuedRecord,
    RunningRecord,
    SucceededRecord,
    TaskAcceptedRecord,
    TaskDetailsRecord,
    TaskStatusRecord,
)
from src.schemas.tasks import (
    AdapterSelection,
    ChatInput,
    GenerationParameters,
    TaskInput,
)
from src.services.operations import InferenceOperations


class TaskValidationError(ValueError):
    pass


class RuntimeUnavailable(RuntimeError):
    pass


class TaskIdempotencyConflict(ValueError):
    pass


class TaskResultNotReady(LookupError):
    pass


class InferenceService:
    def __init__(
        self,
        repository: TaskRepository,
        catalog: CatalogClient,
        operations: InferenceOperations,
    ) -> None:
        self._repository = repository
        self._catalog = catalog
        self._operations = operations

    async def create(
        self,
        tenant_id: UUID,
        deployment_id: UUID,
        task_input: TaskInput,
        generation: GenerationParameters,
        adapter: AdapterSelection,
        idempotency_key: str,
        task_id: UUID,
        operation: ReservationOperation = ReservationOperation.BILLABLE,
    ) -> TaskAcceptedRecord:
        request_data: dict[str, object] = {
            "input": task_input.model_dump(mode="json"),
            "generation": generation.model_dump(mode="json"),
            "adapter": adapter.model_dump(mode="json"),
            "billing_operation": operation.value,
        }
        try:
            existing = await self._operations.get_idempotent_task(
                tenant_id, deployment_id, request_data, idempotency_key
            )
        except IdempotencyConflict as error:
            raise TaskIdempotencyConflict(
                "idempotency key was already used for a different request"
            ) from error
        if existing is not None:
            return self._accepted(existing)
        snapshot = await self._catalog.snapshot(tenant_id, deployment_id)
        self._validate(snapshot, task_input, generation, adapter)
        messages = (
            [{"role": "user", "content": task_input.text}]
            if task_input.kind == "text"
            else [message.model_dump() for message in task_input.messages]
        )
        input_tokens = await self._catalog.tokenize(
            snapshot.deployment_revision_id, messages
        )
        try:
            task, _ = await self._operations.create_task_intent(
                task_id,
                tenant_id,
                snapshot.model_dump(mode="json"),
                request_data,
                input_tokens,
                idempotency_key,
                operation,
            )
        except IdempotencyConflict as error:
            raise TaskIdempotencyConflict(
                "idempotency key was already used for a different request"
            ) from error
        return self._accepted(task)

    @staticmethod
    def _accepted(task: PersistedTaskRecord) -> TaskAcceptedRecord:
        return TaskAcceptedRecord(
            task_id=task.id,
            state=TaskState(task.state),
            accepted_at=task.created_at,
        )

    async def get(self, task_id: UUID, tenant_id: UUID) -> TaskStatusRecord:
        task = await self._operations.get_task_status(task_id, tenant_id)
        return self._status(task)

    async def get_details(self, task_id: UUID, tenant_id: UUID) -> TaskDetailsRecord:
        task = await self._repository.get_owned(task_id, tenant_id)
        return TaskDetailsRecord(
            task_id=task.task_id,
            deployment_id=task.deployment_id,
            status=self._status(task),
        )

    @staticmethod
    def _status(task: OwnedTaskStatus) -> TaskStatusRecord:
        if task.result is not None:
            task_status = SucceededRecord(
                state="succeeded",
                output=task.result.text,
                completed_at=task.result.completed_at,
                input_tokens=task.result.input_tokens,
                output_tokens=task.result.output_tokens,
            )
        elif task.failure is not None:
            task_status = FailedRecord(
                state="failed",
                code=task.failure.code,
                message=task.failure.message,
                completed_at=task.failure.completed_at,
            )
        elif task.state == TaskState.RUNNING:
            if task.attempt is None or task.worker_id is None:
                raise RuntimeError("running task has no active worker attempt")
            task_status = RunningRecord(
                state="running", attempt=task.attempt, worker_id=task.worker_id
            )
        else:
            task_status = QueuedRecord(state="queued")
        return task_status

    async def get_result(self, task_id: UUID, tenant_id: UUID) -> OwnedTaskResult:
        task = await self._repository.get_owned(task_id, tenant_id)
        if task.result is None:
            raise TaskResultNotReady(str(task_id))
        return task.result

    async def get_trial(self, task_id: UUID, tenant_id: UUID) -> TrialTaskRecord:
        return await self._repository.get_trial_owned(task_id, tenant_id)

    async def list_tasks(
        self, tenant_id: UUID, page: int, limit: int
    ) -> tuple[list[TaskHistoryRecord], int]:
        return await self._repository.list_owned(tenant_id, page, limit)

    async def stream_events(
        self, task_id: UUID, tenant_id: UUID, after: int, limit: int
    ) -> list[PersistedStreamEvent]:
        return await self._operations.task_stream_events(
            task_id, tenant_id, after, limit
        )

    def _validate(
        self,
        snapshot: DeploymentInferenceSnapshot,
        task_input: TaskInput,
        generation: GenerationParameters,
        adapter: AdapterSelection,
    ) -> None:
        if (
            isinstance(task_input, ChatInput)
            and task_input.stream
            and not snapshot.streaming
        ):
            raise TaskValidationError("streaming is not supported by deployment")
        if generation.max_output_tokens > snapshot.max_output_tokens:
            raise TaskValidationError("max_output_tokens exceeds deployment limit")
        if generation.temperature > snapshot.max_temperature:
            raise TaskValidationError("temperature exceeds deployment limit")
        input_length = (
            len(task_input.text)
            if task_input.kind == "text"
            else sum(len(message.content) for message in task_input.messages)
        )
        if input_length > snapshot.max_input_characters:
            raise TaskValidationError("input exceeds deployment limit")
        if adapter.kind == "lora":
            raise TaskValidationError("LoRA adapter is not enabled")
        if not isinstance(snapshot.runtime, ReadyRuntime):
            raise RuntimeUnavailable("deployment runtime unavailable")
