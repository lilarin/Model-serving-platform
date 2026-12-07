from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from common.enums.runtime import AdapterSupport, RuntimeReadiness
from common.schemas.catalog import DeploymentCapabilities
from common.schemas.base import VersionedSchema


class ReadyRuntime(VersionedSchema):
    readiness: Literal[RuntimeReadiness.READY]
    endpoint: str = Field(min_length=1)


class UnavailableRuntime(VersionedSchema):
    readiness: Literal[RuntimeReadiness.NOT_READY]


RuntimeEndpoint = Annotated[
    ReadyRuntime | UnavailableRuntime,
    Field(discriminator="readiness"),
]


class DeploymentInferenceSnapshot(VersionedSchema):
    deployment_id: UUID
    deployment_name: str
    deployment_revision_id: UUID
    model_version_id: UUID
    artifact_revision: str = Field(min_length=1)
    model_identifier: str = Field(min_length=1)
    runtime: RuntimeEndpoint
    max_input_characters: int = Field(gt=0)
    max_output_tokens: int = Field(gt=0)
    max_temperature: float = Field(ge=0)
    streaming: bool
    adapter_support: AdapterSupport


class DeploymentInferenceContext(VersionedSchema):
    snapshot: DeploymentInferenceSnapshot
    capabilities: DeploymentCapabilities


class TokenizationMessage(BaseModel):
    model_config = ConfigDict(extra="forbid")

    role: Literal["system", "developer", "user", "assistant"]
    content: str = Field(min_length=1)


class RuntimeTokenizeRequest(VersionedSchema):
    deployment_revision_id: UUID
    messages: list[TokenizationMessage] = Field(min_length=1)


class RuntimeTokenizeResponse(VersionedSchema):
    count: int = Field(ge=0)
