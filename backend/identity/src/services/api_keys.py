import hashlib
import hmac
import secrets
from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

from pydantic import SecretStr

from src.dataclasses.identity import ApiKeyRecord, CreatedApiKey, Identity
from src.repositories.identity import PostgresIdentityRepository
from src.repositories.unit_of_work import PostgresIdentityUnitOfWork


def api_key_digest(api_key: str, secret: bytes) -> str:
    return hmac.new(secret, api_key.encode(), hashlib.sha256).hexdigest()


class ApiKeyService:
    def __init__(
        self,
        repository: PostgresIdentityRepository,
        unit_of_work: PostgresIdentityUnitOfWork,
        secret: SecretStr,
    ) -> None:
        self._repository = repository
        self._unit_of_work = unit_of_work
        self._secret = secret.get_secret_value().encode()

    async def create(self, identity: Identity, expires_in_days: int) -> CreatedApiKey:
        raw_key = f"platform_{secrets.token_urlsafe(32)}"
        key_id = uuid4()
        expires_at = datetime.now(UTC) + timedelta(days=expires_in_days)
        async with self._unit_of_work.transaction() as (repository, _):
            await repository.create_key(
                key_id,
                identity.user_id,
                identity.tenant_id,
                identity.role,
                api_key_digest(raw_key, self._secret),
                expires_at,
            )
        return CreatedApiKey(
            key_id=key_id, expires_at=expires_at, revoked_at=None, api_key=raw_key
        )

    async def list(self, identity: Identity) -> list[ApiKeyRecord]:
        return await self._repository.list_keys(identity.user_id, identity.tenant_id)

    async def revoke(self, key_id: UUID, identity: Identity) -> None:
        async with self._unit_of_work.transaction() as (repository, _):
            if not await repository.revoke_key(
                key_id, identity.user_id, identity.tenant_id, datetime.now(UTC)
            ):
                raise LookupError("api key")
