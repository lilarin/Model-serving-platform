from collections.abc import AsyncIterator

import httpx
from common.schemas.runtime import DeploymentInferenceSnapshot, ReadyRuntime
from pydantic import BaseModel, ConfigDict, Field, TypeAdapter

from src.schemas.streaming import StreamCompleted, StreamDelta
from common.schemas.inference_tasks import ChatInput, GenerationParameters, TaskInput, TextInput


class RuntimeMessage(BaseModel):
    model_config = ConfigDict(extra="ignore")
    content: str


class RuntimeChoice(BaseModel):
    model_config = ConfigDict(extra="ignore")
    message: RuntimeMessage


class RuntimeUsage(BaseModel):
    prompt_tokens: int = Field(ge=0)
    completion_tokens: int = Field(ge=0)


class RuntimeResponse(BaseModel):
    model_config = ConfigDict(extra="ignore")
    choices: list[RuntimeChoice] = Field(min_length=1)
    usage: RuntimeUsage


class RuntimeDeltaPayload(BaseModel):
    model_config = ConfigDict(extra="ignore")
    content: str | None = None


class RuntimeStreamChoice(BaseModel):
    model_config = ConfigDict(extra="ignore")
    delta: RuntimeDeltaPayload


class RuntimeStreamPayload(BaseModel):
    model_config = ConfigDict(extra="ignore")
    choices: list[RuntimeStreamChoice]
    usage: RuntimeUsage | None = None


RuntimeStreamUpdate = StreamDelta | StreamCompleted


class RuntimeClient:
    def __init__(self, http: httpx.AsyncClient) -> None:
        self.http = http

    async def generate(
        self,
        snapshot_data: dict[str, object],
        input_data: dict[str, object],
        generation_data: dict[str, int | float],
    ) -> tuple[str, int, int]:
        snapshot = DeploymentInferenceSnapshot.model_validate(snapshot_data)
        if not isinstance(snapshot.runtime, ReadyRuntime):
            raise RuntimeError("deployment runtime unavailable")
        task_input = TypeAdapter(TaskInput).validate_python(input_data)
        generation = GenerationParameters.model_validate(generation_data)
        messages = (
            [{"role": "user", "content": task_input.text}]
            if isinstance(task_input, TextInput)
            else [message.model_dump() for message in task_input.messages]
        )
        response = await self.http.post(
            f"{snapshot.runtime.endpoint.rstrip('/')}/chat/completions",
            json={
                "model": snapshot.model_identifier,
                "messages": messages,
                "max_tokens": generation.max_output_tokens,
                "temperature": generation.temperature,
            },
            timeout=None,
        )
        response.raise_for_status()
        payload = RuntimeResponse.model_validate_json(response.content)
        return (
            payload.choices[0].message.content,
            payload.usage.prompt_tokens,
            payload.usage.completion_tokens,
        )

    async def stream_generate(
        self,
        snapshot_data: dict[str, object],
        input_data: dict[str, object],
        generation_data: dict[str, int | float],
    ) -> AsyncIterator[RuntimeStreamUpdate]:
        snapshot = DeploymentInferenceSnapshot.model_validate(snapshot_data)
        if not isinstance(snapshot.runtime, ReadyRuntime):
            raise RuntimeError("deployment runtime unavailable")
        task_input = TypeAdapter(TaskInput).validate_python(input_data)
        if not isinstance(task_input, ChatInput):
            raise ValueError("streaming requires chat input")
        generation = GenerationParameters.model_validate(generation_data)
        payload = {
            "model": snapshot.model_identifier,
            "messages": [message.model_dump() for message in task_input.messages],
            "max_tokens": generation.max_output_tokens,
            "temperature": generation.temperature,
            "stream": True,
            "stream_options": {"include_usage": True},
        }
        async with self.http.stream(
            "POST",
            f"{snapshot.runtime.endpoint.rstrip('/')}/chat/completions",
            json=payload,
            timeout=None,
        ) as response:
            response.raise_for_status()
            usage: RuntimeUsage | None = None
            saw_done = False
            async for line in response.aiter_lines():
                if not line.startswith("data:"):
                    continue
                data = line.removeprefix("data:").strip()
                if data == "[DONE]":
                    saw_done = True
                    break
                chunk = RuntimeStreamPayload.model_validate_json(data)
                if chunk.usage is not None:
                    usage = chunk.usage
                for choice in chunk.choices:
                    if choice.delta.content:
                        yield StreamDelta(kind="delta", content=choice.delta.content)
            if not saw_done:
                raise RuntimeError(
                    "model runtime stream ended without a terminal marker"
                )
            if usage is None:
                raise RuntimeError("model runtime stream did not include token usage")
            yield StreamCompleted(
                kind="completed",
                input_tokens=usage.prompt_tokens,
                output_tokens=usage.completion_tokens,
            )
