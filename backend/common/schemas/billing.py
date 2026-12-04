from datetime import date, datetime
from decimal import Decimal
from typing import Annotated, Literal
from uuid import UUID

from pydantic import Field

from common.enums.billing import (
    BillingTransitionStatus,
    ReservationOperation,
    ReservationRejectionReason,
    ReservationReleaseReason,
)
from common.schemas.base import VersionedSchema


class TenantWalletSummariesRequest(VersionedSchema):
    tenant_ids: list[UUID] = Field(min_length=1)


class TenantWalletSummary(VersionedSchema):
    tenant_id: UUID
    available_eur: Decimal = Field(ge=0)
    reserved_eur: Decimal = Field(ge=0)


class TenantWalletSummariesResponse(VersionedSchema):
    wallets: list[TenantWalletSummary]


class BillableReserveRequest(VersionedSchema):
    operation: Literal[ReservationOperation.BILLABLE]
    task_id: UUID
    tenant_id: UUID
    deployment_id: UUID
    deployment_name: str
    accepted_at: datetime
    input_tokens: int = Field(ge=0)
    max_output_tokens: int = Field(gt=0)


class TrialReserveRequest(VersionedSchema):
    operation: Literal[ReservationOperation.TRIAL]
    task_id: UUID
    tenant_id: UUID
    deployment_id: UUID
    deployment_name: str
    accepted_at: datetime
    input_tokens: int = Field(ge=0)


BillingReserveRequest = Annotated[
    BillableReserveRequest | TrialReserveRequest,
    Field(discriminator="operation"),
]


class BillableReservation(VersionedSchema):
    kind: Literal["billable_reserved"]
    task_id: UUID
    tenant_id: UUID
    reserved_eur: Decimal = Field(ge=0)
    input_rate_eur_per_million: Decimal = Field(ge=0)
    output_rate_eur_per_million: Decimal = Field(ge=0)


class TrialReservation(VersionedSchema):
    kind: Literal["trial_reserved"]
    task_id: UUID
    tenant_id: UUID
    usage_date: date
    daily_request_limit: int = Field(gt=0)


class ReservationRejected(VersionedSchema):
    kind: Literal["rejected"]
    operation: ReservationOperation
    task_id: UUID
    reason: ReservationRejectionReason


BillingReserveResponse = Annotated[
    BillableReservation | TrialReservation | ReservationRejected,
    Field(discriminator="kind"),
]


class BillingReleaseRequest(VersionedSchema):
    task_id: UUID
    tenant_id: UUID
    reason: ReservationReleaseReason
    completed_at: datetime | None = None


class BillingReleaseResponse(VersionedSchema):
    task_id: UUID
    status: BillingTransitionStatus
    released_eur: Decimal = Field(ge=0)


class BillingSettleRequest(VersionedSchema):
    task_id: UUID
    tenant_id: UUID
    input_tokens: int = Field(ge=0)
    output_tokens: int = Field(ge=0)
    completed_at: datetime | None = None


class BillingSettleResponse(VersionedSchema):
    task_id: UUID
    status: BillingTransitionStatus
    charged_eur: Decimal = Field(ge=0)
    released_eur: Decimal = Field(ge=0)
