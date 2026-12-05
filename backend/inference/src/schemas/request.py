from datetime import datetime
from uuid import UUID

from common.enums.billing import ReservationOperation
from common.schemas.runtime import DeploymentInferenceSnapshot
from pydantic import BaseModel, ConfigDict

from src.schemas.tasks import GenerationParameters, TaskInput


class InferenceRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    task_id: UUID
    tenant_id: UUID
    deployment_id: UUID
    deployment_name: str
    snapshot: DeploymentInferenceSnapshot
    input: TaskInput
    generation: GenerationParameters
    input_tokens: int
    operation: ReservationOperation
    accepted_at: datetime


class InferenceReply(BaseModel):
    model_config = ConfigDict(extra="forbid")
    kind: str
    content: str | None = None
    output: str | None = None
    input_tokens: int | None = None
    output_tokens: int | None = None
    completed_at: datetime | None = None
    code: str | None = None
    message: str | None = None
