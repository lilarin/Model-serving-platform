from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from src.enums.identity import Role


@dataclass(frozen=True)
class Identity:
    user_id: UUID
    tenant_id: UUID
    role: Role


@dataclass(frozen=True)
class AccountCredentials:
    identity: Identity
    password_hash: str


@dataclass(frozen=True)
class ApiKeyCredential:
    credential_id: UUID
    account_id: UUID
    tenant_id: UUID
    role: Role
    expires_at: datetime
    revoked_at: datetime | None


@dataclass(frozen=True)
class ApiKeyRecord:
    key_id: UUID
    expires_at: datetime
    revoked_at: datetime | None


@dataclass(frozen=True)
class CreatedApiKey:
    key_id: UUID
    expires_at: datetime
    revoked_at: datetime | None
    api_key: str


@dataclass(frozen=True)
class TenantAccount:
    tenant_id: UUID
    email: str


