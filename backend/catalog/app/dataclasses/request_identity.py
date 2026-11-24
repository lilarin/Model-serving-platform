from dataclasses import dataclass
from uuid import UUID

from common.enums.credentials import CredentialRole


@dataclass(frozen=True)
class RequestIdentity:
    credential_id: UUID
    account_id: UUID
    tenant_id: UUID
    role: CredentialRole
