from datetime import datetime
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from common.schemas.base import VersionedSchema


class DeploymentCapabilities(BaseModel):
    model_config = ConfigDict(extra="forbid")

    temperature: bool
    streaming: bool
    reasoning_effort: bool
    tools: bool
    structured_output: bool
    multimodal: bool


class DeploymentReference(BaseModel):
    model_config = ConfigDict(extra="forbid")

    deployment_id: UUID
    name: str = Field(min_length=1)
    capabilities: DeploymentCapabilities


class DeploymentRate(VersionedSchema):
    deployment_id: UUID
    input_eur_per_million: Decimal = Field(ge=0)
    output_eur_per_million: Decimal = Field(ge=0)
    updated_at: datetime


class DeploymentDirectoryResponse(VersionedSchema):
    deployments: list[DeploymentReference]


class AdminDeploymentReference(VersionedSchema):
    deployment_id: UUID
    name: str = Field(min_length=1)
    is_public: bool


class AdminDeploymentDirectoryResponse(VersionedSchema):
    deployments: list[AdminDeploymentReference]
