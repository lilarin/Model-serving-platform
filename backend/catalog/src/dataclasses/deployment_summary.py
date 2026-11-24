from dataclasses import dataclass
from uuid import UUID

from common.schemas.catalog import DeploymentCapabilities

from src.enums.adapter import AdapterKind


@dataclass(frozen=True)
class GenerationLimits:
    max_input_characters: int
    max_output_tokens: int
    max_temperature: float


@dataclass(frozen=True)
class GenerationDefaults:
    max_output_tokens: int
    temperature: float


@dataclass(frozen=True)
class DeploymentSummary:
    deployment_id: UUID
    name: str
    current_revision_id: UUID
    model_version_id: UUID
    generation_limits: GenerationLimits
    generation_defaults: GenerationDefaults
    capabilities: DeploymentCapabilities
    adapter_support: AdapterKind


@dataclass(frozen=True)
class DeploymentRuntime:
    deployment: DeploymentSummary
    deployment_revision_id: UUID
    model_identifier: str
    source_uri: str
