from datetime import date, datetime
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, Field


class DailyUsage(BaseModel):
    day: date
    requests: int
    trial_requests: int
    charged_eur: Decimal


class UsageDeployment(BaseModel):
    deployment_id: UUID
    deployment_name: str


class UsageCostDay(BaseModel):
    day: date
    charged_eur: Decimal


class UsageCostSeries(BaseModel):
    deployment_id: UUID
    deployment_name: str
    points: list[UsageCostDay]


class UsageCostReport(BaseModel):
    start_date: date
    end_date: date
    series: list[UsageCostSeries]


class UsageRequest(BaseModel):
    task_id: UUID
    deployment_id: UUID
    deployment_name: str
    accepted_at: datetime
    status: str
    input_tokens: int = Field(ge=0)
    output_tokens: int = Field(ge=0)
    charged_eur: Decimal = Field(ge=0)
