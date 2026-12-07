from uuid import UUID

from common.schemas.inference_tasks import AdapterSelection, GenerationParameters, TaskInput
from pydantic import BaseModel, ConfigDict


class CreateTaskRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    deployment_id: UUID
    input: TaskInput
    generation: GenerationParameters
    adapter: AdapterSelection
