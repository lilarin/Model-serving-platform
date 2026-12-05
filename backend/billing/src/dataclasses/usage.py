from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from uuid import UUID


@dataclass(frozen=True)
class BillingUsageRequest:
    task_id: UUID
    deployment_id: UUID
    deployment_name: str
    accepted_at: datetime
    completed_at: datetime | None
    status: str
    input_tokens: int
    output_tokens: int
    charged_eur: Decimal
    trial: bool


@dataclass(frozen=True)
class BillingUsageDeployment:
    deployment_id: UUID
    deployment_name: str


@dataclass(frozen=True)
class BillingDailyUsage:
    day: object
    requests: int
    trial_requests: int
    charged_eur: Decimal
