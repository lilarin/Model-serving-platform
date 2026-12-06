from typing import Literal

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
