from dataclasses import dataclass
from datetime import datetime
from uuid import UUID


@dataclass(frozen=True)
class IdentityOutboxEvent:
    event_id: UUID
    event_type: str
    payload: str
    occurred_at: datetime


@dataclass(frozen=True)
class IdentityOutboxClaim:
    claim_token: UUID
    events: tuple[IdentityOutboxEvent, ...]
