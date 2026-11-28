from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field


class StreamDelta(BaseModel):
    model_config = ConfigDict(extra="forbid")
    kind: Literal["delta"]
    content: str


class StreamCompleted(BaseModel):
    model_config = ConfigDict(extra="forbid")
    kind: Literal["completed"]
    input_tokens: int = Field(ge=0)
    output_tokens: int = Field(ge=0)


class StreamFailed(BaseModel):
    model_config = ConfigDict(extra="forbid")
    kind: Literal["failed"]
    code: str
    message: str


TaskStreamEvent = Annotated[
    StreamDelta | StreamCompleted | StreamFailed,
    Field(discriminator="kind"),
]


class PersistedStreamEvent(BaseModel):
    sequence: int = Field(ge=0)
    event: TaskStreamEvent
