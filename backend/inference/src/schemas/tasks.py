from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class TextInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    kind: Literal["text"]
    text: str = Field(min_length=1)


class ChatMessage(BaseModel):
    model_config = ConfigDict(extra="forbid")
    role: Literal["system", "developer", "user", "assistant"]
    content: str = Field(min_length=1)


class ChatInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    kind: Literal["chat"]
    messages: list[ChatMessage] = Field(min_length=1)
    stream: bool = False


TaskInput = Annotated[TextInput | ChatInput, Field(discriminator="kind")]


class GenerationParameters(BaseModel):
    model_config = ConfigDict(extra="forbid")
    max_output_tokens: int = Field(gt=0)
    temperature: float = Field(ge=0)


class NoAdapter(BaseModel):
    model_config = ConfigDict(extra="forbid")
    kind: Literal["none"]


class LoraAdapter(BaseModel):
    model_config = ConfigDict(extra="forbid")
    kind: Literal["lora"]
    adapter_version_id: UUID


AdapterSelection = Annotated[NoAdapter | LoraAdapter, Field(discriminator="kind")]
