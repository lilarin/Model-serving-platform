from enum import StrEnum


class ModelRuntimeState(StrEnum):
    STOPPED = "stopped"
    DISABLED = "disabled"
    STARTING = "starting"
    READY = "ready"
    STOPPING = "stopping"
    FAILED = "failed"
