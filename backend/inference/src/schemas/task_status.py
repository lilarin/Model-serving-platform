from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, Field

from src.enums.task_state import TaskState


class TaskAcceptedRecord(BaseModel):
    task_id: UUID
    state: TaskState
    accepted_at: datetime


class PersistedTaskRecord(BaseModel):
    id: UUID
    state: TaskState
    created_at: datetime


class QueuedRecord(BaseModel):
    state: Literal["queued"]


class RunningRecord(BaseModel):
    state: Literal["running"]
    attempt: int
    worker_id: str


class SucceededRecord(BaseModel):
    state: Literal["succeeded"]
    output: str
    completed_at: datetime
    input_tokens: int
    output_tokens: int


class FailedRecord(BaseModel):
    state: Literal["failed"]
    code: str
    message: str
    completed_at: datetime


TaskStatusRecord = Annotated[
    QueuedRecord | RunningRecord | SucceededRecord | FailedRecord,
    Field(discriminator="state"),
]


class TaskDetailsRecord(BaseModel):
    task_id: UUID
    deployment_id: UUID
    status: TaskStatusRecord
