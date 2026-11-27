from typing import Any
from uuid import UUID

from tortoise import fields
from tortoise.models import Model


class AuditEventModel(Model):
    id = fields.UUIDField(primary_key=True)
    tenant_id = fields.UUIDField(db_index=True)
    actor_user_id: fields.UUIDField[UUID | None] = fields.UUIDField(null=True)
    event_type = fields.CharField(max_length=64, db_index=True)
    aggregate_id = fields.UUIDField(db_index=True)
    metadata_payload: fields.JSONField[dict[str, Any]] = fields.JSONField()
    created_at = fields.DatetimeField()

    class Meta(Model.Meta):
        schema = "inference"
        table = "audit_events"
