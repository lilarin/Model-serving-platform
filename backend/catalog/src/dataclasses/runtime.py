from dataclasses import dataclass

from src.enums.model_runtime import ModelRuntimeState


@dataclass(frozen=True)
class RuntimeNotConfigured:
    pass


@dataclass(frozen=True)
class RuntimeConfiguration:
    enabled: bool
    state: ModelRuntimeState
    endpoint: str


RuntimeSnapshot = RuntimeNotConfigured | RuntimeConfiguration


@dataclass(frozen=True)
class RuntimeDeploymentStatus:
    ready: bool
    serving: bool
    failure: str | None
    ready_replicas: int
    available_replicas: int
