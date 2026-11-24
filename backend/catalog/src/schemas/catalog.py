from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, Field


class ModelRuntimeSpec(BaseModel):
    deployment_revision_id: UUID
    model_version_id: UUID
    model_identifier: str
    source_uri: str
    concurrency_limit: int = Field(gt=0)


class RuntimeConfigurationCommand(BaseModel):
    enabled: bool
    replicas: int = Field(gt=0)
    gpu_memory_gib: Decimal = Field(gt=0)
