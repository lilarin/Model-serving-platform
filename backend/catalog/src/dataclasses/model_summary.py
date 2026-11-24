from dataclasses import dataclass
from uuid import UUID


@dataclass(frozen=True)
class ModelSummary:
    model_id: UUID
    name: str


@dataclass(frozen=True)
class ModelVersionSummary:
    version_id: UUID
    model_id: UUID
    artifact_revision: str
    registry_name: str
    registry_version: str
    source_uri: str
