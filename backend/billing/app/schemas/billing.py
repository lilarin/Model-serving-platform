from datetime import datetime
from decimal import Decimal
from typing import Generic, Literal, TypeVar
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class RateUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    input_eur_per_million: Decimal = Field(ge=0, decimal_places=6)
    output_eur_per_million: Decimal = Field(ge=0, decimal_places=6)


class CreditRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    amount_eur: Decimal = Field(gt=0, decimal_places=12)


class BalanceResponse(BaseModel):
    tenant_id: UUID
    available_eur: Decimal
    reserved_eur: Decimal
    updated_at: datetime


class RateResponse(BaseModel):
    deployment_id: UUID
    input_eur_per_million: Decimal
    output_eur_per_million: Decimal
    updated_at: datetime


class AdminWalletSummaryResponse(BaseModel):
    tenant_id: UUID
    available_eur: Decimal
    reserved_eur: Decimal


class AdminWalletSummariesRequest(BaseModel):
    tenant_ids: list[UUID]


class PublicDeploymentPriceResponse(BaseModel):
    deployment_id: UUID
    deployment_name: str
    input_eur_per_million: Decimal
    output_eur_per_million: Decimal


class LedgerResponse(BaseModel):
    id: UUID
    task_id: UUID | None
    kind: str
    amount_eur: Decimal
    created_at: datetime


T = TypeVar("T")


class Page(BaseModel, Generic[T]):
    items: list[T]
    page: int = Field(gt=0)
    limit: int = Field(gt=0)
    total: int = Field(ge=0)


class PublicLedgerResponse(BaseModel):
    id: UUID
    task_id: UUID | Literal["account"]
    kind: str
    amount_eur: Decimal
    available_delta_eur: Decimal
    reserved_delta_eur: Decimal
    input_tokens: int
    output_tokens: int
    created_at: datetime
