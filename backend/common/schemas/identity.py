from uuid import UUID

from common.schemas.base import VersionedSchema


class TenantAccountResponse(VersionedSchema):
    tenant_id: UUID
    email: str


class TenantAccountLookupResponse(VersionedSchema):
    account: TenantAccountResponse | None
