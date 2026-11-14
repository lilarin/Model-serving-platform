from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID

from pydantic import Field

from common.enums.credentials import CredentialRejectionReason, CredentialRole
from common.schemas.base import VersionedSchema


class CredentialResolveRequest(VersionedSchema):
    credential: str = Field(min_length=1)


class CredentialResolved(VersionedSchema):
    kind: Literal["resolved"]
    credential_id: UUID
    account_id: UUID
    tenant_id: UUID
    role: CredentialRole
    expires_at: datetime


class CredentialRejected(VersionedSchema):
    kind: Literal["rejected"]
    reason: CredentialRejectionReason


CredentialResolveResponse = Annotated[
    CredentialResolved | CredentialRejected,
    Field(discriminator="kind"),
]
