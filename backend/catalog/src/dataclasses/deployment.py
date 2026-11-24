from dataclasses import dataclass
from uuid import UUID

from src.dataclasses.runtime import RuntimeSnapshot
from src.enums.adapter import AdapterKind


@dataclass(frozen=True)
class DeploymentRevisionSnapshot:
    revision_id: UUID
    model_version_id: UUID
    artifact_revision: str
    max_input_characters: int
    max_output_tokens: int
    max_temperature: float
    streaming: bool
    adapter_support: AdapterKind
    runtime: RuntimeSnapshot


@dataclass(frozen=True)
class MissingDeploymentRevision:
    pass


CurrentDeploymentRevision = DeploymentRevisionSnapshot | MissingDeploymentRevision


@dataclass(frozen=True)
class DeploymentInferenceRecord:
    deployment_id: UUID
    deployment_name: str
    revision: CurrentDeploymentRevision
