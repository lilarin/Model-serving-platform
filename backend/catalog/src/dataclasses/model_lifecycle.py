from dataclasses import dataclass
from uuid import UUID


@dataclass(frozen=True, slots=True)
class LocalModelDeployment:
    model_id: UUID
    model_name: str
    hf_model: str
    hf_revision: str
    deployment_id: UUID
    deployment_name: str
    runtime_enabled: bool
    runtime_state: str
    replicas: int
    gpu_memory_gib: float
