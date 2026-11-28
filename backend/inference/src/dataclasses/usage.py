from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
from uuid import UUID

from src.dataclasses.task_status import OwnedTaskFailure
from src.enums.task_state import TaskState


@dataclass(frozen=True, slots=True)
class DailyUsageRecord:
    day: date
    requests: int
    trial_requests: int
    charged_eur: Decimal


@dataclass(frozen=True, slots=True)
class UsageDeploymentRecord:
    deployment_id: UUID
    deployment_name: str | None


@dataclass(frozen=True, slots=True)
class UsageCostDayRecord:
    day: date
    charged_eur: Decimal


@dataclass(frozen=True, slots=True)
class UsageCostSeriesRecord:
    deployment_id: UUID
    deployment_name: str | None
    points: list[UsageCostDayRecord]


@dataclass(frozen=True, slots=True)
class UsageRequestRecord:
    task_id: UUID
    deployment_id: UUID
    deployment_name: str | None
    accepted_at: datetime
    input_payload: dict[str, object]
    state: TaskState
    is_trial: bool
    charged_eur: Decimal
    input_tokens: int
    output_tokens: int
    output: str | None
    completed_at: datetime | None
    failure: OwnedTaskFailure | None
    attempt: int | None
    worker_id: str | None
