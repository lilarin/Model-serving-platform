from dataclasses import dataclass
from uuid import UUID

from common.schemas.catalog import DeploymentCapabilities


@dataclass(frozen=True)
class DeploymentReference:
    deployment_id: UUID
    name: str
    capabilities: DeploymentCapabilities


@dataclass(frozen=True)
class AdminDeploymentReference:
    deployment_id: UUID
    name: str
    is_public: bool
