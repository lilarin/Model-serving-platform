from uuid import UUID

from src.dataclasses.audit import AuditEventRecord
from src.repositories.audit import AuditRepository


class AuditService:
    def __init__(self, repository: AuditRepository, max_page_size: int) -> None:
        self._repository = repository
        self._max_page_size = max_page_size

    async def list(
        self, tenant_id: UUID, page: int, limit: int
    ) -> tuple[list[AuditEventRecord], int]:
        if limit > self._max_page_size:
            raise ValueError("limit exceeds configured maximum")
        return await self._repository.list(tenant_id, page, limit)
