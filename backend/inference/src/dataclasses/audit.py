from dataclasses import dataclass
from datetime import datetime
from uuid import UUID


@dataclass(frozen=True)
class AuditEventRecord:
    event_id: UUID
    event_type: str
    aggregate_id: UUID
    created_at: datetime
