from enum import StrEnum


class InferenceFailureCode(StrEnum):
    INCOMPATIBLE_CONFIGURATION = "incompatible_configuration"
    ENGINE_UNAVAILABLE = "engine_unavailable"
    INFERENCE_TIMEOUT = "inference_timeout"
    ENGINE_ERROR = "engine_error"
    QUEUE_TIMEOUT = "queue_timeout"
    ATTEMPTS_EXHAUSTED = "attempts_exhausted"
