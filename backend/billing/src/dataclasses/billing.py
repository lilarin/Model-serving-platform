from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from uuid import UUID

from src.enums.ledger import LedgerKind


@dataclass(frozen=True)
class BillingRate:
    deployment_id: UUID
    input_eur_per_million: Decimal
    output_eur_per_million: Decimal
    updated_at: datetime


@dataclass(frozen=True)
class PublicDeploymentPrice:
    deployment_id: UUID
    deployment_name: str
    input_eur_per_million: Decimal
    output_eur_per_million: Decimal


@dataclass(frozen=True)
class BillingWallet:
    available_eur: Decimal
    reserved_eur: Decimal
    updated_at: datetime


@dataclass(frozen=True)
class BillingWalletSummary:
    tenant_id: UUID
    available_eur: Decimal
    reserved_eur: Decimal


@dataclass(frozen=True)
class BillingLedgerEntry:
    id: UUID
    task_id: UUID | None
    kind: LedgerKind
    amount_eur: Decimal
    available_delta_eur: Decimal
    reserved_delta_eur: Decimal
    input_tokens: int
    output_tokens: int
    created_at: datetime
