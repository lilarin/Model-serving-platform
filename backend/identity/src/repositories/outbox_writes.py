from common.schemas.identity import TenantRegistered

from models.identity import OutboxEventModel


class PostgresIdentityOutboxWriteRepository:
    async def add(self, event: TenantRegistered) -> None:
        await OutboxEventModel.create(
            id=event.event_id,
            event_type=event.event_type,
            payload=event.model_dump_json(),
            occurred_at=event.occurred_at,
        )
