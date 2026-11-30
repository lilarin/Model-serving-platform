import asyncio
import logging
from typing import Any, cast
from uuid import UUID

import httpx
from arq import Retry
from common.enums.inference import InferenceFailureCode
from redis.asyncio import Redis
from redis.exceptions import RedisError

from app.config import Settings
from src.exceptions.task_execution import StaleAttemptError
from src.integrations.runtime import RuntimeClient
from src.integrations.streaming import TaskStreamNotifier
from src.schemas.streaming import StreamCompleted, StreamDelta
from src.services.task_operations import InferenceTaskOperations

logger = logging.getLogger(__name__)


def failure_code(error: BaseException) -> InferenceFailureCode:
    if isinstance(error, (asyncio.CancelledError, httpx.TimeoutException)):
        return InferenceFailureCode.INFERENCE_TIMEOUT
    if isinstance(error, httpx.ConnectError):
        return InferenceFailureCode.ENGINE_UNAVAILABLE
    return InferenceFailureCode.ENGINE_ERROR


async def notify_task_change(notifier: TaskStreamNotifier, task_id: UUID) -> None:
    try:
        await notifier.publish(task_id)
    except RedisError:
        logger.exception("Task stream notification failed")


async def process_task(ctx: dict[str, Any], task_id: str) -> None:
    task_uuid = UUID(task_id)
    operations = cast(InferenceTaskOperations, ctx["operations"])
    runtime = cast(RuntimeClient, ctx["runtime"])
    redis = cast(Redis, ctx["redis"])
    settings = cast(Settings, ctx["settings"])
    notifier = TaskStreamNotifier(redis, settings.event_stream)
    task = await operations.claim_task(
        task_uuid,
        settings.worker_id,
        settings.max_attempts,
    )
    if task is None:
        await notify_task_change(notifier, task_uuid)
        return

    streaming = task.input_payload.get("stream") is True
    stream_sequence = 0
    try:
        if task.snapshot is None:
            raise ValueError("task has no deployment snapshot")
        if streaming:
            output_parts: list[str] = []
            usage: StreamCompleted | None = None
            async for event in runtime.stream_generate(
                task.snapshot,
                task.input_payload,
                task.generation_payload,
            ):
                if isinstance(event, StreamDelta):
                    await operations.append_stream_delta(
                        task.task_id,
                        task.attempt_id,
                        stream_sequence,
                        event.content,
                    )
                    output_parts.append(event.content)
                    stream_sequence += 1
                    await notify_task_change(notifier, task.task_id)
                else:
                    usage = event
            if usage is None:
                raise RuntimeError("model runtime did not return final token usage")
            output = "".join(output_parts)
            input_tokens = usage.input_tokens
            output_tokens = usage.output_tokens
        else:
            output, input_tokens, output_tokens = await runtime.generate(
                task.snapshot,
                task.input_payload,
                task.generation_payload,
            )
        await operations.finish_task(
            task.task_id,
            task.attempt_id,
            output,
            input_tokens,
            output_tokens,
            streaming,
            stream_sequence,
        )
    except StaleAttemptError:
        return
    except (Exception, asyncio.CancelledError) as error:
        try:
            retry = await operations.retry_or_fail(
                task.task_id,
                task.attempt_id,
                task.attempt_number,
                settings.max_attempts,
                failure_code(error),
                str(error),
                streaming,
                stream_sequence,
            )
        except StaleAttemptError:
            return
        await notify_task_change(notifier, task.task_id)
        if retry:
            raise Retry() from error
        return

    await notify_task_change(notifier, task.task_id)
