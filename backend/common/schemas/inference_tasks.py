from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from common.schemas.inference import ChatMessage
from common.schemas.runtime import DeploymentInferenceSnapshot


class TextInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    kind: Literal["text"]
    text: str = Field(min_length=1)

    @property
    def tokenization_messages(self) -> list[dict[str, str]]:
        return [{"role": "user", "content": self.text}]

    @property
    def input_characters(self) -> int:
        return len(self.text)


class ChatInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    kind: Literal["chat"]
    messages: list[ChatMessage] = Field(min_length=1)
    stream: bool = False

    @property
    def tokenization_messages(self) -> list[dict[str, str]]:
        return [message.model_dump() for message in self.messages]

    @property
    def input_characters(self) -> int:
        return sum(len(message.content) for message in self.messages)


TaskInput = Annotated[TextInput | ChatInput, Field(discriminator="kind")]


class GenerationParameters(BaseModel):
    model_config = ConfigDict(extra="forbid")
    max_output_tokens: int = Field(gt=0)
    temperature: float = Field(ge=0)


class InferenceLimitExceeded(ValueError):
    pass


def validate_inference_limits(
    task_input: TaskInput,
    generation: GenerationParameters,
    snapshot: DeploymentInferenceSnapshot,
    output_token_parameter: str,
) -> None:
    if generation.max_output_tokens > snapshot.max_output_tokens:
        raise InferenceLimitExceeded(
            f"{output_token_parameter} exceeds deployment limit"
        )
    if generation.temperature > snapshot.max_temperature:
        raise InferenceLimitExceeded("temperature exceeds deployment limit")
    if task_input.input_characters > snapshot.max_input_characters:
        raise InferenceLimitExceeded("input exceeds deployment limit")


class NoAdapter(BaseModel):
    model_config = ConfigDict(extra="forbid")
    kind: Literal["none"]


class LoraAdapter(BaseModel):
    model_config = ConfigDict(extra="forbid")
    kind: Literal["lora"]
    adapter_version_id: UUID


AdapterSelection = Annotated[NoAdapter | LoraAdapter, Field(discriminator="kind")]
