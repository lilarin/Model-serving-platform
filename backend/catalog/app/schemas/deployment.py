from uuid import UUID

from common.schemas.catalog import DeploymentCapabilities
from pydantic import BaseModel, ConfigDict, Field


class GenerationLimits(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    max_input_characters: int = Field(gt=0)
    max_output_tokens: int = Field(gt=0)
    max_temperature: float = Field(ge=0)


class GenerationDefaults(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    max_output_tokens: int = Field(gt=0)
    temperature: float = Field(ge=0)


class DeploymentSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    deployment_id: UUID
    name: str
    current_revision_id: UUID
    model_version_id: UUID
    generation_limits: GenerationLimits
    generation_defaults: GenerationDefaults
    capabilities: DeploymentCapabilities
    adapter_support: str


class AdminDeploymentOption(BaseModel):
    deployment_id: UUID
    name: str
    is_public: bool
