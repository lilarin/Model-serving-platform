from datetime import UTC, datetime
from uuid import UUID, uuid4

from common.enums.billing import ReservationOperation
from common.schemas.inference_tasks import GenerationParameters, TaskInput
from common.schemas.runtime import DeploymentInferenceSnapshot
from pydantic import BaseModel, ConfigDict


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

    @classmethod
    def prepare(
        cls,
        tenant_id: UUID,
        snapshot: DeploymentInferenceSnapshot,
        task_input: TaskInput,
        generation: GenerationParameters,
        input_tokens: int,
        operation: ReservationOperation,
    ) -> "InferenceRequest":
        return cls(
            task_id=uuid4(),
            tenant_id=tenant_id,
            deployment_id=snapshot.deployment_id,
            deployment_name=snapshot.deployment_name,
            snapshot=snapshot,
            input=task_input,
            generation=generation,
            input_tokens=input_tokens,
            operation=operation,
            accepted_at=datetime.now(UTC),
        )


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
