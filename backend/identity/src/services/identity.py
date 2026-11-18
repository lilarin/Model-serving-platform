from datetime import UTC, datetime
from uuid import UUID, uuid4

from common.schemas.identity import TenantRegistered
from pwdlib import PasswordHash
from pydantic import SecretStr

from src.dataclasses.identity import Identity, TenantAccount
from src.enums.identity import Role
from src.repositories.identity import PostgresIdentityRepository
from src.repositories.unit_of_work import PostgresIdentityUnitOfWork
from src.services.jwt_tokens import create_access_token

password_hash = PasswordHash.recommended()


class IdentityService:
    def __init__(
        self,
        repository: PostgresIdentityRepository,
        unit_of_work: PostgresIdentityUnitOfWork,
        jwt_secret: SecretStr,
        token_minutes: int,
    ) -> None:
        self._repository = repository
        self._unit_of_work = unit_of_work
        self._jwt_secret = jwt_secret
        self._token_minutes = token_minutes

    async def tenant_account(self, tenant_id: UUID) -> TenantAccount | None:
        return await self._repository.tenant_account(tenant_id)

    async def register(self, email: str, password: str) -> tuple[str, Identity]:
        now = datetime.now(UTC)
        user_id = uuid4()
        tenant_id = uuid4()
        event = TenantRegistered(
            schema_version="v1",
            event_type="identity.tenant_registered.v1",
            event_id=uuid4(),
            account_id=user_id,
            tenant_id=tenant_id,
            occurred_at=now,
        )
        async with self._unit_of_work.transaction() as (
            identity_repository,
            outbox_repository,
        ):
            identity = await identity_repository.create_account(
                user_id,
                tenant_id,
                email.lower(),
                password_hash.hash(password),
                Role.CLIENT,
                now,
            )
            await outbox_repository.add(event)
        return create_access_token(
            identity, self._jwt_secret, self._token_minutes
        ), identity

    async def login(self, email: str, password: str) -> tuple[str, Identity]:
        account = await self._repository.account(email.lower())
        if not password_hash.verify(password, account.password_hash):
            raise LookupError("invalid credentials")
        return create_access_token(
            account.identity, self._jwt_secret, self._token_minutes
        ), account.identity
