from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from src.enums.task_state import TaskState


@dataclass(frozen=True, slots=True)
class OwnedTaskResult:
    text: str
    input_tokens: int
    output_tokens: int
    completed_at: datetime


@dataclass(frozen=True, slots=True)
class OwnedTaskFailure:
    code: str
    message: str
    completed_at: datetime


@dataclass(frozen=True, slots=True)
class OwnedTaskStatus:
    task_id: UUID
    deployment_id: UUID
    state: TaskState
    attempt: int | None
    worker_id: str | None
    result: OwnedTaskResult | None
    failure: OwnedTaskFailure | None


@dataclass(frozen=True, slots=True)
class TaskHistoryRecord:
    task_id: UUID
    accepted_at: datetime
    deployment_revision_id: UUID
    model_version_id: UUID
    adapter: dict[str, str]
    state: TaskState
    attempt: int | None = None
    worker_id: str | None = None
    result: OwnedTaskResult | None = None
    failure: OwnedTaskFailure | None = None


@dataclass(frozen=True, slots=True)
class TrialTaskRecord:
    task_id: UUID
    deployment_id: UUID
    deployment_name: str
    accepted_at: datetime
    input_payload: dict[str, object]
    state: TaskState
    input_tokens: int
    output: str | None
    output_tokens: int | None
    completed_at: datetime | None
    failure: OwnedTaskFailure | None
    attempt: int | None
    worker_id: str | None


@dataclass(frozen=True, slots=True)
class OutboxRecord:
    id: UUID
    aggregate_id: UUID
    event_type: str
    payload: str
    claim_token: UUID | None


@dataclass(frozen=True, slots=True)
class ReservationIntentRecord:
    id: UUID
    tenant_id: UUID
    deployment_id: UUID
    generation_payload: dict[str, int | float]
    billing_operation: str
    input_tokens: int
    state: TaskState


@dataclass(frozen=True, slots=True)
class WorkerTaskRecord:
    task_id: UUID
    attempt_id: UUID
    attempt_number: int
    snapshot: dict[str, object] | None
    input_payload: dict[str, object]
    generation_payload: dict[str, int | float]
