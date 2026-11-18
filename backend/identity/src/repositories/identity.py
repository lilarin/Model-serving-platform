from uuid import UUID

from models.identity import AccountModel, ApiKeyModel
from src.dataclasses.identity import (
    AccountCredentials,
    ApiKeyCredential,
    ApiKeyRecord,
    Identity,
    TenantAccount,
)
from src.enums.identity import Role


class PostgresIdentityRepository:
    async def list_tenants(
        self, page: int, limit: int
    ) -> tuple[list[TenantAccount], int]:
        rows = (
            await AccountModel.all()
            .order_by("email", "id")
            .offset((page - 1) * limit)
            .limit(limit)
        )
        total = await AccountModel.all().count()
        return [TenantAccount(row.tenant_id, row.email) for row in rows], total

    async def tenant_account(self, tenant_id: UUID) -> TenantAccount | None:
        account = (
            await AccountModel.filter(tenant_id=tenant_id)
            .order_by("email", "id")
            .first()
        )
        if account is None:
            return None
        return TenantAccount(account.tenant_id, account.email)

    async def account(self, email: str) -> AccountCredentials:
        account = await AccountModel.get_or_none(email=email)
        if account is None:
            raise LookupError("account")
        return AccountCredentials(
            Identity(account.id, account.tenant_id, Role(account.role)),
            account.password_hash,
        )

    async def list_keys(self, user_id: UUID, tenant_id: UUID) -> list[ApiKeyRecord]:
        rows = await ApiKeyModel.filter(user_id=user_id, tenant_id=tenant_id).order_by(
            "-expires_at"
        )
        return [
            ApiKeyRecord(
                key_id=row.id, expires_at=row.expires_at, revoked_at=row.revoked_at
            )
            for row in rows
        ]

    async def credential(self, digest: str) -> ApiKeyCredential | None:
        row = await ApiKeyModel.get_or_none(digest=digest)
        if row is None:
            return None
        return ApiKeyCredential(
            row.id,
            row.user_id,
            row.tenant_id,
            Role(row.role),
            row.expires_at,
            row.revoked_at,
        )
