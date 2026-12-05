from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class ModelArtifact:
    registry_name: str
    registry_version: str
    source_uri: str
    delete_registered_model: bool
