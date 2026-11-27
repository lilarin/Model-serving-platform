from enum import StrEnum


class TaskState(StrEnum):
    AWAITING_RESERVATION = "awaiting_reservation"
    QUEUED = "queued"
    RUNNING = "running"
    SUCCEEDED = "succeeded"
    FAILED = "failed"
