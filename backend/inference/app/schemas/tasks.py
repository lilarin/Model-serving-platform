from uuid import UUID

from pydantic import BaseModel, ConfigDict

from src.schemas.tasks import AdapterSelection, GenerationParameters, TaskInput


class CreateTaskRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    deployment_id: UUID
    input: TaskInput
    generation: GenerationParameters
    adapter: AdapterSelection
