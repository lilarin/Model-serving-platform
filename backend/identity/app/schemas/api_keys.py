from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class CreateApiKeyRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    expires_in_days: int = Field(default=365, gt=0, le=3650)


class ApiKeyView(BaseModel):
    key_id: UUID
    expires_at: datetime
    revoked_at: datetime | None


class ApiKeyCreated(ApiKeyView):
    api_key: str
