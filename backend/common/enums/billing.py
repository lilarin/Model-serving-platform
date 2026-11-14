from enum import StrEnum


class ReservationOperation(StrEnum):
    BILLABLE = "billable"
    TRIAL = "trial"


class ReservationRejectionReason(StrEnum):
    INSUFFICIENT_BALANCE = "insufficient_balance"
    DAILY_TRIAL_LIMIT_REACHED = "daily_trial_limit_reached"
    DEPLOYMENT_RATE_NOT_CONFIGURED = "deployment_rate_not_configured"


class BillingFailureCode(StrEnum):
    USAGE_EXCEEDS_RESERVATION = "usage_exceeds_reservation"


class ReservationReleaseReason(StrEnum):
    TASK_NOT_FINALIZED = "task_not_finalized"
    TASK_FAILED = "task_failed"


class BillingTransitionStatus(StrEnum):
    APPLIED = "applied"
    ALREADY_APPLIED = "already_applied"
