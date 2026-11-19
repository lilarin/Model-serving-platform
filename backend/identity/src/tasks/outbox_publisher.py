import logging
from datetime import UTC, datetime, timedelta

from common.schemas.identity import TenantRegistrationAcknowledged
from pydantic import ValidationError

from src.integrations.streams import (
    IdentityEventAcknowledgementStream,
    IdentityEventStream,
)
from src.repositories.outbox_unit_of_work import PostgresIdentityOutboxUnitOfWork

logger = logging.getLogger(__name__)


class OutboxPublisher:
    def __init__(
        self,
        unit_of_work: PostgresIdentityOutboxUnitOfWork,
        publisher: IdentityEventStream,
        acknowledgements: IdentityEventAcknowledgementStream,
        retry_interval_seconds: int,
        consumer_group: str,
        consumer_name: str,
        claim_idle_ms: int,
        batch_size: int,
        block_ms: int,
    ) -> None:
        self._unit_of_work = unit_of_work
        self._publisher = publisher
        self._acknowledgements = acknowledgements
        self._retry_interval_seconds = retry_interval_seconds
        self._consumer_group = consumer_group
        self._consumer_name = consumer_name
        self._claim_idle_ms = claim_idle_ms
        self._batch_size = batch_size
        self._block_ms = block_ms

    async def publish_once(self) -> None:
        now = datetime.now(UTC)
        async with self._unit_of_work.transaction() as repository:
            batch = await repository.claim_pending_batch(
                now,
                now - timedelta(seconds=self._retry_interval_seconds),
                now + timedelta(seconds=self._retry_interval_seconds),
            )
        for event in batch.events:
            await self._publisher.publish(event)
            async with self._unit_of_work.transaction() as repository:
                await repository.mark_published(
                    event.event_id, batch.claim_token, datetime.now(UTC)
                )

    async def run_forever(self) -> None:
        await self._acknowledgements.ensure_consumer_group(self._consumer_group)
        while True:
            await self._consume_pending_acknowledgements()
            await self.publish_once()
            messages = await self._acknowledgements.read_messages(
                self._consumer_group,
                self._consumer_name,
                self._batch_size,
                self._block_ms,
            )
            await self._consume_acknowledgements(messages)

    async def _consume_pending_acknowledgements(self) -> None:
        messages = await self._acknowledgements.pending_messages(
            self._consumer_group,
            self._consumer_name,
            self._claim_idle_ms,
            self._batch_size,
        )
        await self._consume_acknowledgements(messages)

    async def _consume_acknowledgements(self, messages: list[tuple[str, str]]) -> None:
        for message_id, payload in messages:
            try:
                acknowledgement = TenantRegistrationAcknowledged.model_validate_json(
                    payload
                )
                async with self._unit_of_work.transaction() as repository:
                    acknowledged = await repository.acknowledge(
                        acknowledgement.source_event_id,
                        acknowledgement.tenant_id,
                        acknowledgement.acknowledged_at,
                    )
                if not acknowledged:
                    raise ValueError(
                        "registration acknowledgement does not match outbox"
                    )
            except (ValidationError, ValueError) as error:
                logger.warning("Identity event acknowledgement rejected: %s", error)
                continue
            await self._acknowledgements.acknowledge_message(
                self._consumer_group, message_id
            )
