from src.dataclasses.identity import TenantAccount
from src.repositories.identity import PostgresIdentityRepository


class TenantAdministrationService:
    def __init__(self, repository: PostgresIdentityRepository) -> None:
        self._repository = repository

    async def list_tenants(
        self, page: int, limit: int
    ) -> tuple[list[TenantAccount], int]:
        return await self._repository.list_tenants(page, limit)
