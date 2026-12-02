from typing import Literal

from common.schemas.catalog import DeploymentCapabilities
from pydantic import AliasChoices, BaseModel, ConfigDict, Field

from src.schemas.tasks import ChatMessage


class ChatCompletionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    model: str = Field(min_length=1)
    messages: list[ChatMessage] = Field(min_length=1)
    max_completion_tokens: int = Field(
        default=128,
        gt=0,
        validation_alias=AliasChoices("max_completion_tokens", "max_tokens"),
    )
    temperature: float = Field(default=0.2, ge=0)
    stream: bool = Field(
        default=False,
        description="Return generated tokens as Server-Sent Events when true.",
    )


class ChatCompletionMessage(BaseModel):
    role: Literal["assistant"] = "assistant"
    content: str


class ChatCompletionChoice(BaseModel):
    index: Literal[0] = 0
    message: ChatCompletionMessage
    finish_reason: Literal["stop"] = "stop"


class ChatCompletionUsage(BaseModel):
    prompt_tokens: int
    completion_tokens: int
    total_tokens: int


class ChatCompletionResponse(BaseModel):
    id: str
    object: Literal["chat.completion"] = "chat.completion"
    created: int
    model: str
    choices: list[ChatCompletionChoice]
    usage: ChatCompletionUsage


class OpenAIModel(BaseModel):
    id: str
    object: Literal["model"] = "model"
    owned_by: Literal["platform"] = "platform"
    capabilities: DeploymentCapabilities


class OpenAIModelList(BaseModel):
    object: Literal["list"] = "list"
    data: list[OpenAIModel]
