from datetime import UTC, datetime
from uuid import UUID, uuid4

from common.schemas.tasks import BillingTaskOutcome
from pydantic import TypeAdapter
from tortoise.expressions import F, Q

from models.billing import OutcomeOutboxModel
from src.dataclasses.outbox import LeasedOutcome

outcome_adapter = TypeAdapter(BillingTaskOutcome)


class BillingOutcomeRepository:
    async def for_task(self, task_id: UUID) -> BillingTaskOutcome | None:
        row = await OutcomeOutboxModel.get_or_none(task_id=task_id)
        return outcome_adapter.validate_python(row.payload) if row is not None else None

    async def republish_for_task(self, task_id: UUID, available_at: datetime) -> None:
        row = await OutcomeOutboxModel.select_for_update().get_or_none(
            task_id=task_id, acknowledged_at__isnull=False
        )
        if row is None:
            return
        generation = uuid4()
        await OutcomeOutboxModel.filter(event_id=row.event_id).update(
            delivery_generation=generation,
            payload={**row.payload, "delivery_generation": str(generation)},
            acknowledged_at=None,
            available_at=available_at,
            lease_owner=None,
            lease_until=None,
        )

    async def add(self, outcome: BillingTaskOutcome) -> None:
        now = datetime.now(UTC)
        await OutcomeOutboxModel.create(
            event_id=outcome.event_id,
            task_id=outcome.task_id,
            delivery_generation=outcome.delivery_generation or outcome.event_id,
            payload=outcome.model_dump(mode="json"),
            created_at=now,
            available_at=now,
        )

    async def lease(
        self, owner: str, now: datetime, lease_until: datetime, limit: int
    ) -> list[LeasedOutcome]:
        rows = (
            await OutcomeOutboxModel.filter(
                Q(lease_until__isnull=True) | Q(lease_until__lte=now),
                acknowledged_at__isnull=True,
                available_at__lte=now,
            )
            .order_by("created_at")
            .select_for_update(skip_locked=True)
            .limit(limit)
        )
        if rows:
            await OutcomeOutboxModel.filter(
                event_id__in=[row.event_id for row in rows]
            ).update(
                lease_owner=owner,
                lease_until=lease_until,
                attempts=F("attempts") + 1,
            )
        return [
            LeasedOutcome(
                outcome=outcome_adapter.validate_python(row.payload),
                attempts=row.attempts + 1,
            )
            for row in rows
        ]

    async def mark_published(
        self, event_id: UUID, owner: str, published_at: datetime, retry_at: datetime
    ) -> None:
        await OutcomeOutboxModel.filter(
            event_id=event_id, lease_owner=owner, acknowledged_at__isnull=True
        ).update(
            published_at=published_at,
            available_at=retry_at,
            lease_owner=None,
            lease_until=None,
        )

    async def acknowledge(
        self,
        event_id: UUID,
        task_id: UUID,
        delivery_generation: UUID,
        acknowledged_at: datetime,
    ) -> bool:
        outcome = OutcomeOutboxModel.filter(event_id=event_id, task_id=task_id)
        updated = await outcome.filter(
            delivery_generation=delivery_generation, acknowledged_at__isnull=True
        ).update(acknowledged_at=acknowledged_at, lease_owner=None, lease_until=None)
        return bool(updated) or await outcome.exists()

    async def retry(self, event_id: UUID, owner: str, available_at: datetime) -> None:
        await OutcomeOutboxModel.filter(
            event_id=event_id, lease_owner=owner, acknowledged_at__isnull=True
        ).update(available_at=available_at, lease_owner=None, lease_until=None)
