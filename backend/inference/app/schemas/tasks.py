from datetime import datetime
from decimal import Decimal
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from src.enums.task_state import TaskState
from src.schemas.tasks import AdapterSelection, GenerationParameters, TaskInput


class CreateTaskRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    deployment_id: UUID
    input: TaskInput
    generation: GenerationParameters
    adapter: AdapterSelection


class TaskAccepted(BaseModel):
    task_id: UUID
    state: TaskState
    accepted_at: datetime


class TaskHistoryUsage(BaseModel):
    prompt_tokens: int
    completion_tokens: int


class TaskHistoryQueued(BaseModel):
    state: Literal["queued"]


class TaskHistoryRunning(BaseModel):
    state: Literal["running"]
    attempt: int
    worker_id: str


class TaskHistorySucceeded(BaseModel):
    state: Literal["succeeded"]
    output: str
    completed_at: datetime
    usage: TaskHistoryUsage


class TaskHistoryFailed(BaseModel):
    state: Literal["failed"]
    code: Literal["internal_error"]
    message: str
    completed_at: datetime


TaskHistoryStatus = Annotated[
    TaskHistoryQueued | TaskHistoryRunning | TaskHistorySucceeded | TaskHistoryFailed,
    Field(discriminator="state"),
]


class TaskHistoryItem(BaseModel):
    task_id: UUID
    accepted_at: datetime
    deployment_revision_id: UUID
    model_version_id: UUID
    adapter: AdapterSelection
    status: TaskHistoryStatus


class TaskResponse(BaseModel):
    task_id: UUID
    deployment_id: UUID
    status: TaskHistoryStatus


class TaskResultUsage(BaseModel):
    prompt_tokens: int
    completion_tokens: int


class TaskResultResponse(BaseModel):
    task_id: UUID
    text: str
    completed_at: datetime
    usage: TaskResultUsage


class TrialQueued(BaseModel):
    state: Literal["queued"]


class TrialRunning(BaseModel):
    state: Literal["running"]
    attempt: int
    worker_id: str


class TrialSucceeded(BaseModel):
    state: Literal["succeeded"]
    output: str
    completed_at: datetime
    usage: TaskHistoryUsage


class TrialFailed(BaseModel):
    state: Literal["failed"]
    code: str
    message: str
    completed_at: datetime


TrialStatus = Annotated[
    TrialQueued | TrialRunning | TrialSucceeded | TrialFailed,
    Field(discriminator="state"),
]


class TrialRequestDetail(BaseModel):
    task_id: UUID
    deployment_id: UUID
    deployment_name: str
    accepted_at: datetime
    input: TaskInput
    status: TrialStatus
    is_trial: Literal[True] = True
    charged_eur: Decimal = Decimal("0")
    input_tokens: int
    output_tokens: int
    output: str | None
