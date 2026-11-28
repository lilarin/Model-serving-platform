from uuid import UUID

from tortoise.backends.base.client import BaseDBAsyncClient

from models.audit import AuditEventModel
from src.dataclasses.audit import AuditEventRecord


class AuditRepository:
    def __init__(self, connection: BaseDBAsyncClient | None = None) -> None:
        self._connection = connection

    async def list(
        self, tenant_id: UUID, page: int, limit: int
    ) -> tuple[list[AuditEventRecord], int]:
        query = AuditEventModel.filter(tenant_id=tenant_id).using_db(self._connection)
        total = await query.count()
        events = await (
            query.order_by("-created_at", "-id").offset((page - 1) * limit).limit(limit)
        )
        return [
            AuditEventRecord(
                event_id=event.id,
                event_type=event.event_type,
                aggregate_id=event.aggregate_id,
                created_at=event.created_at,
            )
            for event in events
        ], total
