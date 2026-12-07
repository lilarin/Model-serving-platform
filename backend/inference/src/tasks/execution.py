from collections.abc import AsyncIterator
from datetime import UTC, datetime

from common.enums.billing import ReservationOperation, ReservationReleaseReason
from common.schemas.billing import (
    BillableReserveRequest,
    BillingReleaseRequest,
    BillingSettleRequest,
    ReservationRejected,
    TrialReserveRequest,
)
from common.schemas.inference_messages import InferenceReply, InferenceRequest
from common.schemas.inference_tasks import ChatInput

from src.integrations.runtime import RuntimeClient
from src.integrations.service_clients import BillingClient
from src.schemas.streaming import StreamCompleted, StreamDelta


async def execute(
    request: InferenceRequest,
    runtime: RuntimeClient,
    billing: BillingClient,
) -> AsyncIterator[InferenceReply]:
    reservation_request = (
        TrialReserveRequest(
            schema_version="v1",
            operation=ReservationOperation.TRIAL,
            task_id=request.task_id,
            tenant_id=request.tenant_id,
            deployment_id=request.deployment_id,
            deployment_name=request.deployment_name,
            accepted_at=request.accepted_at,
            input_tokens=request.input_tokens,
        )
        if request.operation == ReservationOperation.TRIAL
        else BillableReserveRequest(
            schema_version="v1",
            operation=ReservationOperation.BILLABLE,
            task_id=request.task_id,
            tenant_id=request.tenant_id,
            deployment_id=request.deployment_id,
            deployment_name=request.deployment_name,
            accepted_at=request.accepted_at,
            input_tokens=request.input_tokens,
            max_output_tokens=request.generation.max_output_tokens,
        )
    )
    reservation = await billing.reserve(reservation_request)
    if isinstance(reservation, ReservationRejected):
        yield (
            InferenceReply(
                kind="error",
                code=reservation.reason.value,
                message=reservation.reason.value,
            )
        )
        return

    try:
        snapshot = request.snapshot.model_dump(mode="json")
        input_data = request.input.model_dump(mode="json")
        generation = request.generation.model_dump()
        if isinstance(request.input, ChatInput) and request.input.stream:
            usage: StreamCompleted | None = None
            async for event in runtime.stream_generate(
                snapshot, input_data, generation
            ):
                if isinstance(event, StreamDelta):
                    yield InferenceReply(kind="delta", content=event.content)
                else:
                    usage = event
            if usage is None:
                raise RuntimeError("runtime did not return final usage")
            output = None
            input_tokens, output_tokens = usage.input_tokens, usage.output_tokens
        else:
            output, input_tokens, output_tokens = await runtime.generate(
                snapshot, input_data, generation
            )

        completed_at = datetime.now(UTC)
        await billing.settle(
            BillingSettleRequest(
                schema_version="v1",
                task_id=request.task_id,
                tenant_id=request.tenant_id,
                input_tokens=input_tokens,
                output_tokens=output_tokens,
                completed_at=completed_at,
            )
        )
        yield (
            InferenceReply(
                kind="completed",
                output=output,
                input_tokens=input_tokens,
                output_tokens=output_tokens,
                completed_at=completed_at,
            )
        )
    except Exception as error:
        await billing.release(
            BillingReleaseRequest(
                schema_version="v1",
                task_id=request.task_id,
                tenant_id=request.tenant_id,
                reason=ReservationReleaseReason.TASK_FAILED,
                completed_at=datetime.now(UTC),
            )
        )
        yield InferenceReply(kind="error", code="inference_failed", message=str(error))
