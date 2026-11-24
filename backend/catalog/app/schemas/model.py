from uuid import UUID

from pydantic import BaseModel, ConfigDict


class ModelSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    model_id: UUID
    name: str


class ModelVersionSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    version_id: UUID
    model_id: UUID
    artifact_revision: str
    registry_name: str
    registry_version: str
    source_uri: str
