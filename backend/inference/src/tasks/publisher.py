import asyncio
import json
import logging
from uuid import UUID

import httpx
from arq.connections import ArqRedis
from common.enums.billing import ReservationOperation
from common.schemas.billing import (
    BillableReservation,
    BillableReserveRequest,
    ReservationRejected,
    TrialReservation,
    TrialReserveRequest,
)
from common.schemas.tasks import InferenceTaskFailed, InferenceTaskSucceeded
from pydantic import TypeAdapter
from redis.asyncio import Redis
from redis.exceptions import RedisError

from src.dataclasses.task_status import OutboxRecord
from src.enums.outbox_kind import OutboxKind
from src.enums.task_state import TaskState
from src.integrations.service_clients import BillingClient
from src.integrations.streaming import TaskStreamNotifier
from src.schemas.tasks import GenerationParameters
from src.services.task_operations import InferenceTaskOperations

logger = logging.getLogger(__name__)


async def handle_reservation(
    operations: InferenceTaskOperations,
    billing: BillingClient,
    notifier: TaskStreamNotifier,
    event: OutboxRecord,
    claim_token: UUID,
    outbox_retry_seconds: int,
) -> None:
    task = await operations.reservation_intent(event.aggregate_id)
    if task is None:
        await operations.retry_outbox(event.id, claim_token, outbox_retry_seconds)
        return
    if task.state != TaskState.AWAITING_RESERVATION:
        await operations.complete_outbox(event.id, claim_token)
        return
    generation = GenerationParameters.model_validate(task.generation_payload)
    operation = ReservationOperation(task.billing_operation)
    if event.payload != f'{{"operation":"{operation.value}"}}':
        await operations.retry_outbox(event.id, claim_token, outbox_retry_seconds)
        return
    if operation == ReservationOperation.TRIAL:
        request = TrialReserveRequest(
            schema_version="v1",
            operation=ReservationOperation.TRIAL,
            task_id=task.id,
            tenant_id=task.tenant_id,
            deployment_id=task.deployment_id,
        )
    else:
        request = BillableReserveRequest(
            schema_version="v1",
            operation=ReservationOperation.BILLABLE,
            task_id=task.id,
            tenant_id=task.tenant_id,
            deployment_id=task.deployment_id,
            input_tokens=task.input_tokens,
            max_output_tokens=generation.max_output_tokens,
        )
    task_id = task.id
    tenant_id = task.tenant_id
    try:
        reservation = await billing.reserve(request)
    except (httpx.HTTPError, ValueError):
        await operations.retry_outbox(event.id, claim_token, outbox_retry_seconds)
        return

    if (
        isinstance(reservation, ReservationRejected)
        and reservation.operation == operation
        and reservation.task_id == task_id
    ):
        await operations.reject_reservation(
            task_id,
            event.id,
            claim_token,
            reservation.reason.value,
            reservation.reason.value,
        )
        try:
            await notifier.publish(task_id)
        except RedisError:
            logger.exception("Task stream notification failed")
    elif (
        isinstance(reservation, TrialReservation)
        and operation == ReservationOperation.TRIAL
        and reservation.task_id == task_id
        and reservation.tenant_id == tenant_id
    ) or (
        isinstance(reservation, BillableReservation)
        and operation == ReservationOperation.BILLABLE
        and reservation.task_id == task_id
        and reservation.tenant_id == tenant_id
    ):
        await operations.confirm_reservation(task_id, event.id, claim_token)
    else:
        await operations.retry_outbox(event.id, claim_token, outbox_retry_seconds)


async def handle_terminal_event(
    operations: InferenceTaskOperations,
    redis: Redis,
    event: OutboxRecord,
    claim_token: UUID,
    event_stream: str,
    outbox_lease_seconds: int,
    outbox_retry_seconds: int,
    is_replay: bool = False,
) -> None:
    try:
        if event.event_type == OutboxKind.TASK_SUCCEEDED:
            payload = TypeAdapter(InferenceTaskSucceeded).validate_python(
                json.loads(event.payload)
            )
        else:
            payload = TypeAdapter(InferenceTaskFailed).validate_python(
                json.loads(event.payload)
            )
        if not await operations.renew_outbox_claim(
            event.id,
            claim_token,
            outbox_lease_seconds,
            require_missing_outcome=is_replay,
        ):
            return
        await redis.xadd(
            event_stream,
            {"event_id": str(payload.event_id), "payload": event.payload},
        )
    except (ValueError, RedisError):
        await operations.retry_outbox(event.id, claim_token, outbox_retry_seconds)
        return
    await operations.complete_outbox(event.id, claim_token)


async def handle_task_ready(
    operations: InferenceTaskOperations,
    queue: ArqRedis,
    event: OutboxRecord,
    claim_token: UUID,
    outbox_retry_seconds: int,
) -> None:
    try:
        await queue.enqueue_job(
            "process_task",
            str(event.aggregate_id),
            _job_id=str(event.aggregate_id),
        )
    except RedisError:
        await operations.retry_outbox(event.id, claim_token, outbox_retry_seconds)
        return
    await operations.complete_outbox(event.id, claim_token)


async def run(
    operations: InferenceTaskOperations,
    redis: Redis,
    queue: ArqRedis,
    billing: BillingClient,
    event_stream: str,
    outbox_lease_seconds: int,
    terminal_outbox_replay_interval_seconds: int,
    outbox_retry_seconds: int,
) -> None:
    notifier = TaskStreamNotifier(redis, event_stream)
    while True:
        events, replay_events = await operations.claim_outbox(
            outbox_lease_seconds,
            terminal_outbox_replay_interval_seconds,
        )
        claimed_events = [(event, False) for event in events] + [
            (event, True) for event in replay_events
        ]
        for event, is_replay in claimed_events:
            claim_token = event.claim_token
            if claim_token is None:
                continue
            if event.event_type == OutboxKind.RESERVATION_INTENT:
                await handle_reservation(
                    operations,
                    billing,
                    notifier,
                    event,
                    claim_token,
                    outbox_retry_seconds,
                )
            elif event.event_type == OutboxKind.TASK_READY:
                await handle_task_ready(
                    operations,
                    queue,
                    event,
                    claim_token,
                    outbox_retry_seconds,
                )
            else:
                await handle_terminal_event(
                    operations,
                    redis,
                    event,
                    claim_token,
                    event_stream,
                    outbox_lease_seconds,
                    outbox_retry_seconds,
                    is_replay,
                )
        await asyncio.sleep(0.1 if claimed_events else 0.5)
