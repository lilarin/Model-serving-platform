from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from src.enums.model_runtime import ModelRuntimeState


class RuntimeActivationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    state: ModelRuntimeState
    endpoint: str = ""
    message: str = ""


class RuntimeActivationRequest(BaseModel):
    deployment_revision_id: UUID


class RuntimeConfigurationRequest(BaseModel):
    enabled: bool
    replicas: int = Field(gt=0)
    gpu_memory_gib: Decimal = Field(gt=0)


class ModelRuntimeInstance(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    deployment_revision_id: UUID
    runtime_name: str
    service_name: str
    endpoint: str
    enabled: bool
    replicas: int
    gpu_memory_utilization: float
    state: ModelRuntimeState
    error_message: str


class AdminModelRuntimeView(BaseModel):
    model_config = ConfigDict(from_attributes=True)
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


class GpuMemoryView(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    total_bytes: int = Field(gt=0)
    free_bytes: int = Field(ge=0)


class AdminModelRuntimesView(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    gpu_memory: GpuMemoryView | None
    gpu_memory_error: str | None
    gpu_memory_refreshing: bool
    deployments: list[AdminModelRuntimeView]
