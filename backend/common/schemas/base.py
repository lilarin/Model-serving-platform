from typing import Literal

from pydantic import BaseModel, ConfigDict


class VersionedSchema(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["v1"]
