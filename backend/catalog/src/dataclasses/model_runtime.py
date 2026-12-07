from dataclasses import dataclass
from decimal import Decimal
from uuid import UUID

from src.enums.model_runtime import ModelRuntimeState


@dataclass(frozen=True)
class GpuMemory:
    total_bytes: int
    free_bytes: int


@dataclass(frozen=True)
class ModelRuntimeInstance:
    deployment_revision_id: UUID
    runtime_name: str
    service_name: str
    endpoint: str
    enabled: bool
    replicas: int
    gpu_memory_utilization: float
    state: ModelRuntimeState
    error_message: str


@dataclass(frozen=True)
class RuntimeActivationResult:
    state: ModelRuntimeState
    endpoint: str = ""
    message: str = ""


@dataclass(frozen=True)
class AdminModelRuntimeView:
    deployment_id: UUID
    deployment_name: str
    deployment_revision_id: UUID
    enabled: bool
    replicas: int
    available_replicas: int
    gpu_memory_gib: Decimal | None
    rollout_gpu_memory_gib: Decimal | None
    state: ModelRuntimeState
    error_message: str


@dataclass(frozen=True)
class AdminModelRuntimesView:
    gpu_memory: GpuMemory | None
    gpu_memory_error: str | None
    gpu_memory_refreshing: bool
    deployments: list[AdminModelRuntimeView]
