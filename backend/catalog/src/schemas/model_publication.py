from decimal import Decimal
from pathlib import Path
from uuid import UUID

from pydantic import BaseModel, Field


class ModelPublicationRequest(BaseModel):
    source_directory: Path
    model_id: UUID
    tenant_id: UUID
    model_name: str = Field(min_length=1, max_length=255)
    model_identifier: str = Field(min_length=1, max_length=255)
    registry_name: str = Field(
        min_length=1,
        max_length=255,
        pattern=r"^[A-Za-z0-9][A-Za-z0-9_.-]*$",
    )


class CatalogDeploymentRequest(BaseModel):
    deployment_id: UUID
    deployment_revision_id: UUID
    deployment_name: str = Field(min_length=1, max_length=255)
    is_public: bool
    max_input_characters: int = Field(gt=0)
    max_output_tokens: int = Field(gt=0)
    max_temperature: float = Field(ge=0)
    capabilities: dict[str, bool]
    adapter_support: str = Field(pattern=r"^(none|lora)$")
    concurrency_limit: int = Field(gt=0)
    runtime_name: str = Field(min_length=1, max_length=63)
    service_name: str = Field(min_length=1, max_length=63)
    runtime_endpoint: str = Field(min_length=1, max_length=512)
    runtime_replicas: int = Field(gt=0)
    runtime_gpu_memory_bytes: int = Field(gt=0)


class PublishedModelVersion(BaseModel):
    version_id: UUID
    model_id: UUID
    artifact_revision: str
    registry_name: str
    registry_version: str
    source_uri: str
