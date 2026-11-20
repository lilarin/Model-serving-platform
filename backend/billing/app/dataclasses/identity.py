from dataclasses import dataclass
from uuid import UUID

from common.enums.credentials import CredentialRole


@dataclass(frozen=True)
class RequestIdentity:
    tenant_id: UUID
    role: CredentialRole
