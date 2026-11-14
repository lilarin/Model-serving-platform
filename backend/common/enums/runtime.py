from enum import StrEnum


class AdapterSupport(StrEnum):
    NONE = "none"
    LORA = "lora"


class RuntimeReadiness(StrEnum):
    READY = "ready"
    NOT_READY = "not_ready"
