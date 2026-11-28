from datetime import date, datetime
from decimal import Decimal
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from src.schemas.tasks import TaskInput


class UsageSchema(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class DailyUsage(UsageSchema):
    day: date
    requests: int = Field(ge=0)
    trial_requests: int = Field(ge=0)
    charged_eur: Decimal = Field(ge=0)


class UsageDeployment(UsageSchema):
    deployment_id: UUID
    deployment_name: str | None


class UsageCostDay(UsageSchema):
    day: date
    charged_eur: Decimal = Field(ge=0)


class UsageCostSeries(UsageSchema):
    deployment_id: UUID
    deployment_name: str | None
    points: list[UsageCostDay]


class UsageCostReport(UsageSchema):
    start_date: date
    end_date: date
    series: list[UsageCostSeries]


class UsageQueued(UsageSchema):
    state: Literal["queued"]


class UsageRunning(UsageSchema):
    state: Literal["running"]
    attempt: int
    worker_id: str


class UsageTokenCounts(UsageSchema):
    prompt_tokens: int = Field(ge=0)
    completion_tokens: int = Field(ge=0)


class UsageSucceeded(UsageSchema):
    state: Literal["succeeded"]
    output: str
    completed_at: datetime
    usage: UsageTokenCounts


class UsageFailed(UsageSchema):
    state: Literal["failed"]
    code: str
    message: str
    completed_at: datetime


UsageStatus = Annotated[
    UsageQueued | UsageRunning | UsageSucceeded | UsageFailed,
    Field(discriminator="state"),
]


class UsageRequestDetail(UsageSchema):
    task_id: UUID
    deployment_id: UUID
    deployment_name: str | None
    accepted_at: datetime
    input: TaskInput
    status: UsageStatus
    is_trial: bool
    charged_eur: Decimal = Field(ge=0)
    input_tokens: int = Field(ge=0)
    output_tokens: int = Field(ge=0)
    output: str | None
