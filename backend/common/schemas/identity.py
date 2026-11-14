from datetime import datetime
from typing import Literal
from uuid import UUID

from common.schemas.base import VersionedSchema


class TenantRegistered(VersionedSchema):
    event_type: Literal["identity.tenant_registered.v1"]
    event_id: UUID
    account_id: UUID
    tenant_id: UUID
    occurred_at: datetime


class TenantRegistrationAcknowledged(VersionedSchema):
    event_type: Literal["billing.tenant_registration_acknowledged.v1"]
    event_id: UUID
    source_event_id: UUID
    tenant_id: UUID
    acknowledged_at: datetime


class TenantAccountResponse(VersionedSchema):
    tenant_id: UUID
    email: str


class TenantAccountLookupResponse(VersionedSchema):
    account: TenantAccountResponse | None
