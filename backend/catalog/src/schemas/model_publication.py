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


class PublishedModelVersion(BaseModel):
    version_id: UUID
    model_id: UUID
    artifact_revision: str
    registry_name: str
    registry_version: str
    source_uri: str
