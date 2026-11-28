from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

from tortoise.backends.base.client import BaseDBAsyncClient
from tortoise.expressions import Q, Subquery

from models.tasks import OutboxModel
from models.usage import UsageProjectionModel
from src.dataclasses.task_status import OutboxRecord
from src.enums.outbox_kind import OutboxKind


class OutboxRepository:
    def __init__(self, connection: BaseDBAsyncClient | None = None) -> None:
        self._connection = connection

    async def claim_outbox(
        self, lease_seconds: int, limit: int = 100
    ) -> list[OutboxRecord]:
        now = datetime.now(UTC)
        events: list[OutboxModel] = await (
            OutboxModel.filter(
                Q(published_at=None)
                & (Q(lease_until__isnull=True) | Q(lease_until__lte=now))
            )
            .order_by("created_at")
            .select_for_update(skip_locked=True)
            .using_db(self._connection)
            .limit(limit)
        )
        records: list[OutboxRecord] = []
        for event in events:
            event.claim_token = uuid4()
            event.lease_until = now + timedelta(seconds=lease_seconds)
            event.attempt += 1
            await event.save(using_db=self._connection)
            records.append(self._outbox_record(event))
        return records

    async def claim_unprojected_terminal_outbox(
        self, retry_interval_seconds: int, lease_seconds: int, limit: int = 100
    ) -> list[OutboxRecord]:
        now = datetime.now(UTC)
        retry_before = now - timedelta(seconds=retry_interval_seconds)
        unprojected_tasks = Subquery(
            UsageProjectionModel.filter(outcome_event_id=None)
            .using_db(self._connection)
            .values("task_id")
        )
        events: list[OutboxModel] = await (
            OutboxModel.filter(
                Q(lease_until__isnull=True) | Q(lease_until__lte=now),
                event_type__in=(OutboxKind.TASK_SUCCEEDED, OutboxKind.TASK_FAILED),
                published_at__lt=retry_before,
                aggregate_id__in=unprojected_tasks,
            )
            .order_by("published_at")
            .select_for_update(skip_locked=True)
            .using_db(self._connection)
            .limit(limit)
        )
        records: list[OutboxRecord] = []
        for event in events:
            event.claim_token = uuid4()
            event.lease_until = now + timedelta(seconds=lease_seconds)
            event.attempt += 1
            await event.save(using_db=self._connection)
            records.append(self._outbox_record(event))
        return records

    @staticmethod
    def _outbox_record(event: OutboxModel) -> OutboxRecord:
        return OutboxRecord(
            event.id,
            event.aggregate_id,
            event.event_type,
            event.payload,
            event.claim_token,
        )

    async def complete_outbox(self, event_id: UUID, claim_token: UUID) -> bool:
        event = await (
            OutboxModel.filter(id=event_id)
            .select_for_update()
            .using_db(self._connection)
            .first()
        )
        if event is None or event.claim_token != claim_token:
            return False
        event.published_at = datetime.now(UTC)
        event.claim_token = None
        event.lease_until = None
        await event.save(using_db=self._connection)
        return True

    async def retry_outbox(
        self, event_id: UUID, claim_token: UUID, retry_seconds: int
    ) -> bool:
        event = await (
            OutboxModel.filter(id=event_id)
            .select_for_update()
            .using_db(self._connection)
            .first()
        )
        if event is None or event.claim_token != claim_token:
            return False
        event.claim_token = None
        event.lease_until = datetime.now(UTC) + timedelta(seconds=retry_seconds)
        await event.save(using_db=self._connection)
        return True

    async def renew_outbox_claim(
        self,
        event_id: UUID,
        claim_token: UUID,
        lease_seconds: int,
        require_missing_outcome: bool = False,
    ) -> bool:
        event = await (
            OutboxModel.filter(id=event_id)
            .select_for_update()
            .using_db(self._connection)
            .first()
        )
        if event is None or event.claim_token != claim_token:
            return False
        if require_missing_outcome:
            projection = (
                await UsageProjectionModel.filter(task_id=event.aggregate_id)
                .using_db(self._connection)
                .first()
            )
            if projection is None or projection.outcome_event_id is not None:
                event.claim_token = None
                event.lease_until = None
                await event.save(using_db=self._connection)
                return False
        event.lease_until = datetime.now(UTC) + timedelta(seconds=lease_seconds)
        await event.save(using_db=self._connection)
        return True
