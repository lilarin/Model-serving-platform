from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
from uuid import UUID

from src.enums.reservation import TerminalKind


@dataclass(frozen=True)
class BillingReservation:
    task_id: UUID
    tenant_id: UUID
    deployment_id: UUID
    input_tokens: int
    max_output_tokens: int
    input_rate: Decimal
    output_rate: Decimal
    reserved_eur: Decimal
    trial: bool
    usage_date: date
    terminal_kind: TerminalKind
    charged_eur: Decimal
    created_at: datetime


@dataclass(frozen=True)
class TrialDay:
    usage_date: date
    request_count: int
