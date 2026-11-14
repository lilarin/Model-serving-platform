from datetime import datetime
from decimal import Decimal
from typing import Annotated, Literal
from uuid import UUID

from common.enums.billing import BillingFailureCode
from common.enums.inference import InferenceFailureCode
from common.schemas.base import VersionedSchema
from pydantic import Field


class InferenceTaskSucceeded(VersionedSchema):
    event_type: Literal["inference.task_succeeded.v1"]
    event_id: UUID
    task_id: UUID
    tenant_id: UUID
    input_tokens: int = Field(ge=0)
    output_tokens: int = Field(ge=0)
    completed_at: datetime


class InferenceTaskFailed(VersionedSchema):
    event_type: Literal["inference.task_failed.v1"]
    event_id: UUID
    task_id: UUID
    tenant_id: UUID
    failure_code: InferenceFailureCode
    failed_at: datetime


class BillingTaskSucceeded(VersionedSchema):
    event_type: Literal["billing.task_succeeded.v1"]
    outcome_type: Literal["succeeded"]
    event_id: UUID
    source_event_id: UUID
    delivery_generation: UUID | None = None
    task_id: UUID
    tenant_id: UUID
    deployment_id: UUID
    input_tokens: int = Field(ge=0)
    output_tokens: int = Field(ge=0)
    charged_eur: Decimal = Field(ge=0)
    trial: bool
    completed_at: datetime


class BillingTaskFailed(VersionedSchema):
    event_type: Literal["billing.task_failed.v1"]
    outcome_type: Literal["failed"]
    event_id: UUID
    source_event_id: UUID
    delivery_generation: UUID | None = None
    task_id: UUID
    tenant_id: UUID
    deployment_id: UUID
    input_tokens: int = Field(default=0, ge=0)
    output_tokens: int = Field(default=0, ge=0)
    charged_eur: Decimal = Field(default=Decimal(0), ge=0, le=0)
    trial: bool
    failure_code: InferenceFailureCode | BillingFailureCode
    failed_at: datetime


BillingTaskOutcome = Annotated[
    BillingTaskSucceeded | BillingTaskFailed,
    Field(discriminator="outcome_type"),
]


class BillingOutcomeAcknowledged(VersionedSchema):
    event_type: Literal["billing.outcome_acknowledged.v1"]
    event_id: UUID
    outcome_event_id: UUID
    delivery_generation: UUID | None = None
    task_id: UUID
    acknowledged_at: datetime
