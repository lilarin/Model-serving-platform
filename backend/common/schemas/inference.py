from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class ChatMessage(BaseModel):
    model_config = ConfigDict(extra="forbid")

    role: Literal["system", "developer", "user", "assistant"]
    content: str = Field(min_length=1)


class ChatTaskRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    tenant_id: UUID
    deployment_id: UUID
    messages: list[ChatMessage] = Field(min_length=1)
    max_completion_tokens: int = Field(gt=0)
    temperature: float = Field(ge=0)
    idempotency_key: str = Field(min_length=1, max_length=255)
    task_id: UUID
    stream: bool = False


class TaskAccepted(BaseModel):
    task_id: UUID
    state: str
    accepted_at: datetime


class TaskResult(BaseModel):
    task_id: UUID
    output: str
    input_tokens: int
    output_tokens: int
    completed_at: datetime


class TaskStreamDelta(BaseModel):
    model_config = ConfigDict(extra="forbid")

    kind: Literal["delta"]
    content: str


class TaskStreamCompleted(BaseModel):
    model_config = ConfigDict(extra="forbid")

    kind: Literal["completed"]
    input_tokens: int = Field(ge=0)
    output_tokens: int = Field(ge=0)


class TaskStreamFailed(BaseModel):
    model_config = ConfigDict(extra="forbid")

    kind: Literal["failed"]
    code: str
    message: str


TaskStreamPayload = Annotated[
    TaskStreamDelta | TaskStreamCompleted | TaskStreamFailed,
    Field(discriminator="kind"),
]


class TaskStreamEvent(BaseModel):
    sequence: int = Field(ge=0)
    event: TaskStreamPayload
