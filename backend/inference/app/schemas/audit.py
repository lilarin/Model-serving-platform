from datetime import datetime
from uuid import UUID

from pydantic import BaseModel


class AuditEvent(BaseModel):
    event_id: UUID
    event_type: str
    aggregate_id: UUID
    created_at: datetime
