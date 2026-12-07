import asyncio
import json
from collections.abc import AsyncGenerator, AsyncIterator
from contextlib import aclosing
from datetime import UTC, datetime
from uuid import UUID, uuid4

import httpx
from common.enums.billing import ReservationOperation
from common.integrations.inference_rpc import InferenceRpc
from common.schemas.inference_messages import InferenceReply, InferenceRequest
from common.schemas.inference_tasks import (
    ChatInput,
    GenerationParameters,
    InferenceLimitExceeded,
    validate_inference_limits,
)
from fastapi import HTTPException, status

from src.integrations.services import CatalogClient
from src.schemas.openai import (
    ChatCompletionChoice,
    ChatCompletionMessage,
    ChatCompletionRequest,
    ChatCompletionResponse,
    ChatCompletionUsage,
)


class ChatCompletion:
    def __init__(
        self,
        catalog: CatalogClient,
        inference: InferenceRpc,
        timeout_seconds: float,
    ) -> None:
        self.catalog = catalog
        self.inference = inference
        self.timeout_seconds = timeout_seconds

    async def complete(
        self, tenant_id: UUID, body: ChatCompletionRequest
    ) -> ChatCompletionResponse | AsyncGenerator[str, None]:
        task_input = ChatInput(
            kind="chat", messages=body.messages, stream=body.stream
        )
        generation = GenerationParameters(
            max_output_tokens=body.max_completion_tokens,
            temperature=body.temperature,
        )
        try:
            context = await self.catalog.inference_context(tenant_id, body.model)
            snapshot = context.snapshot
            if body.temperature and not context.capabilities.temperature:
                raise HTTPException(
                    status_code=422,
                    detail="temperature is not supported by this deployment",
                )
            if body.stream and not snapshot.streaming:
                raise HTTPException(
                    status_code=422,
                    detail="streaming is not supported by deployment",
                )
            validate_inference_limits(
                task_input, generation, snapshot, "max_completion_tokens"
            )
            input_tokens = await self.catalog.tokenize(
                snapshot.deployment_revision_id, task_input.tokenization_messages
            )
        except InferenceLimitExceeded as error:
            raise HTTPException(status_code=422, detail=str(error)) from error
        except HTTPException:
            raise
        except httpx.HTTPStatusError as error:
            if error.response.status_code == status.HTTP_404_NOT_FOUND:
                detail = "model not found"
            elif error.response.status_code == status.HTTP_409_CONFLICT:
                detail = "model name is ambiguous"
            else:
                detail = "model catalog unavailable"
            raise HTTPException(
                status_code=(
                    status.HTTP_404_NOT_FOUND
                    if error.response.status_code == status.HTTP_404_NOT_FOUND
                    else status.HTTP_409_CONFLICT
                    if error.response.status_code == status.HTTP_409_CONFLICT
                    else status.HTTP_503_SERVICE_UNAVAILABLE
                ),
                detail=detail,
            ) from error
        except (httpx.HTTPError, ValueError) as error:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="model catalog or tokenizer service unavailable",
            ) from error

        request = InferenceRequest.prepare(
            tenant_id,
            snapshot,
            task_input,
            generation,
            input_tokens,
            ReservationOperation.BILLABLE,
        )
        accepted_at = request.accepted_at
        chat_id = f"chatcmpl-{uuid4().hex}"
        created = int(accepted_at.timestamp())
        try:
            if body.stream:
                replies = await self.inference.open_stream(request)
                return self._stream(replies, chat_id, created, body.model)
            reply = await self.inference.request(request, self.timeout_seconds)
        except TimeoutError as error:
            raise HTTPException(
                status_code=504, detail="inference timed out"
            ) from error
        except ValueError as error:
            raise HTTPException(status_code=502, detail=str(error)) from error
        except Exception as error:
            raise HTTPException(
                status_code=503, detail="inference queue unavailable"
            ) from error

        if reply.kind == "error":
            raise self._failure(reply)
        input_tokens = reply.input_tokens or 0
        output_tokens = reply.output_tokens or 0
        return ChatCompletionResponse(
            id=chat_id,
            created=int((reply.completed_at or accepted_at).timestamp()),
            model=body.model,
            choices=[
                ChatCompletionChoice(
                    message=ChatCompletionMessage(content=reply.output or "")
                )
            ],
            usage=ChatCompletionUsage(
                prompt_tokens=input_tokens,
                completion_tokens=output_tokens,
                total_tokens=input_tokens + output_tokens,
            ),
        )

    async def _stream(
        self,
        replies: AsyncIterator[InferenceReply],
        chat_id: str,
        created: int,
        model: str,
    ) -> AsyncGenerator[str, None]:
        yield self._sse(
            self._chunk(chat_id, created, model, {"role": "assistant"}, None)
        )
        try:
            async with aclosing(replies):
                async with asyncio.timeout(self.timeout_seconds):
                    async for reply in replies:
                        if reply.kind == "delta":
                            yield self._sse(
                                self._chunk(
                                    chat_id,
                                    created,
                                    model,
                                    {"content": reply.content or ""},
                                    None,
                                )
                            )
                        elif reply.kind == "completed":
                            input_tokens = reply.input_tokens or 0
                            output_tokens = reply.output_tokens or 0
                            yield self._sse(
                                self._chunk(
                                    chat_id,
                                    created,
                                    model,
                                    {},
                                    "stop",
                                    {
                                        "prompt_tokens": input_tokens,
                                        "completion_tokens": output_tokens,
                                        "total_tokens": input_tokens + output_tokens,
                                    },
                                )
                            )
                            yield self._sse("[DONE]")
                            return
                        else:
                            yield self._sse(self._error(reply))
                            yield self._sse("[DONE]")
                            return
        except TimeoutError:
            yield self._sse(
                {
                    "error": {
                        "message": "inference timed out",
                        "type": "server_error",
                        "param": None,
                        "code": "inference_timeout",
                    }
                }
            )
            yield self._sse("[DONE]")

    @staticmethod
    def _failure(reply: InferenceReply) -> HTTPException:
        code = reply.code or "internal_error"
        status_code = (
            status.HTTP_402_PAYMENT_REQUIRED
            if code == "insufficient_balance"
            else status.HTTP_429_TOO_MANY_REQUESTS
            if code == "daily_trial_limit_reached"
            else status.HTTP_502_BAD_GATEWAY
        )
        return HTTPException(
            status_code=status_code, detail=reply.message or "inference failed"
        )

    @staticmethod
    def _error(reply: InferenceReply) -> dict[str, object]:
        return {
            "error": {
                "message": reply.message,
                "type": "server_error",
                "param": None,
                "code": reply.code,
            }
        }

    @staticmethod
    def _chunk(
        chat_id: str,
        created: int,
        model: str,
        delta: dict[str, str],
        finish_reason: str | None,
        usage: dict[str, int] | None = None,
    ) -> dict[str, object]:
        value: dict[str, object] = {
            "id": chat_id,
            "object": "chat.completion.chunk",
            "created": created,
            "model": model,
            "choices": [{"index": 0, "delta": delta, "finish_reason": finish_reason}],
        }
        if usage is not None:
            value["usage"] = usage
        return value

    @staticmethod
    def _sse(payload: object) -> str:
        return f"data: {json.dumps(payload, separators=(',', ':'))}\n\n"
