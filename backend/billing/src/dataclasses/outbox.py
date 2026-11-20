from dataclasses import dataclass

from common.schemas.tasks import BillingTaskOutcome


@dataclass(frozen=True)
class LeasedOutcome:
    outcome: BillingTaskOutcome
    attempts: int
