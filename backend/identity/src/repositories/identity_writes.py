from datetime import datetime
from uuid import UUID

from models.identity import AccountModel, ApiKeyModel
from src.dataclasses.identity import Identity
from src.enums.identity import Role


class PostgresIdentityWriteRepository:
    async def create_account(
        self,
        user_id: UUID,
        tenant_id: UUID,
        email: str,
        password_hash: str,
        role: Role,
        created_at: datetime,
    ) -> Identity:
        await AccountModel.create(
            id=user_id,
            tenant_id=tenant_id,
            email=email,
            password_hash=password_hash,
            role=role.value,
            created_at=created_at,
        )
        return Identity(user_id=user_id, tenant_id=tenant_id, role=role)

    async def create_key(
        self,
        key_id: UUID,
        user_id: UUID,
        tenant_id: UUID,
        role: Role,
        digest: str,
        expires_at: datetime,
    ) -> None:
        await ApiKeyModel.create(
            id=key_id,
            user_id=user_id,
            tenant_id=tenant_id,
            role=role.value,
            digest=digest,
            expires_at=expires_at,
        )

    async def revoke_key(
        self, key_id: UUID, user_id: UUID, tenant_id: UUID, now: datetime
    ) -> bool:
        row = await ApiKeyModel.select_for_update().get_or_none(
            id=key_id, user_id=user_id, tenant_id=tenant_id
        )
        if row is None or row.revoked_at is not None:
            return False
        row.revoked_at = now
        await row.save(update_fields=["revoked_at"])
        return True
