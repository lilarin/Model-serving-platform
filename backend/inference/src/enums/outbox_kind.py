from enum import StrEnum


class OutboxKind(StrEnum):
    RESERVATION_INTENT = "reservation_intent"
    TASK_READY = "inference.task_ready.v1"
    TASK_SUCCEEDED = "inference.task_succeeded.v1"
    TASK_FAILED = "inference.task_failed.v1"
