from datetime import datetime
from uuid import UUID, uuid4

from common.schemas.identity import TenantRegistered
from tortoise.expressions import Q

from models.identity import OutboxEventModel
from src.dataclasses.outbox import IdentityOutboxClaim, IdentityOutboxEvent


class PostgresOutboxRepository:
    def __init__(self, batch_size: int) -> None:
        self._batch_size = batch_size

    async def claim_pending_batch(
        self, now: datetime, available_before: datetime, claimed_until: datetime
    ) -> IdentityOutboxClaim:
        claim_token = uuid4()
        rows = await (
            OutboxEventModel.select_for_update(skip_locked=True)
            .filter(acknowledged_at__isnull=True)
            .filter(
                Q(published_at__isnull=True) | Q(published_at__lte=available_before)
            )
            .filter(Q(claim_until__isnull=True) | Q(claim_until__lte=now))
            .order_by("occurred_at", "id")
            .limit(self._batch_size)
        )
        for row in rows:
            row.claim_token = claim_token
            row.claim_until = claimed_until
        if rows:
            await OutboxEventModel.bulk_update(rows, ["claim_token", "claim_until"])
        events = tuple(
            IdentityOutboxEvent(row.id, row.event_type, row.payload, row.occurred_at)
            for row in rows
        )
        return IdentityOutboxClaim(claim_token, events)

    async def mark_published(
        self, event_id: UUID, claim_token: UUID, published_at: datetime
    ) -> bool:
        updated = await OutboxEventModel.filter(
            id=event_id, claim_token=claim_token
        ).update(
            published_at=published_at,
            claim_token=None,
            claim_until=None,
        )
        return updated > 0

    async def acknowledge(
        self, event_id: UUID, tenant_id: UUID, acknowledged_at: datetime
    ) -> bool:
        row = await OutboxEventModel.select_for_update().get_or_none(id=event_id)
        if row is None:
            return False
        event = TenantRegistered.model_validate_json(row.payload)
        if event.tenant_id != tenant_id:
            return False
        if row.acknowledged_at is None:
            row.acknowledged_at = acknowledged_at
            await row.save(update_fields=["acknowledged_at"])
        return True
