from datetime import datetime
from typing import Any
from uuid import UUID

from tortoise import fields
from tortoise.models import Model


class TaskModel(Model):
    id = fields.UUIDField(primary_key=True)
    tenant_id = fields.UUIDField(db_index=True)
    deployment_id = fields.UUIDField(db_index=True)
    deployment_revision_id = fields.UUIDField()
    model_version_id = fields.UUIDField()
    state = fields.CharField(max_length=32, db_index=True)
    input_payload: fields.JSONField[dict[str, Any]] = fields.JSONField()
    generation_payload: fields.JSONField[dict[str, int | float]] = fields.JSONField()
    adapter_payload: fields.JSONField[dict[str, str]] = fields.JSONField()
    input_tokens = fields.IntField()
    created_at = fields.DatetimeField()
    snapshot: fields.JSONField[dict[str, Any] | None] = fields.JSONField(null=True)
    idempotency_key = fields.CharField(max_length=255, null=True)
    billing_operation = fields.CharField(
        max_length=16, default="billable", db_default="billable"
    )

    class Meta(Model.Meta):
        schema = "inference"
        table = "tasks"
        unique_together = (("tenant_id", "idempotency_key"),)


class AttemptModel(Model):
    id = fields.UUIDField(primary_key=True)
    task: fields.ForeignKeyRelation[TaskModel] = fields.ForeignKeyField(
        "inference.TaskModel",
        related_name=False,
        on_delete=fields.NO_ACTION,
        source_field="task_id",
        db_index=True,
    )
    task_id: UUID
    worker_session_id = fields.UUIDField(db_index=True)
    attempt_number = fields.IntField()
    active = fields.BooleanField()

    class Meta(Model.Meta):
        schema = "inference"
        table = "task_attempts"


class TaskResultModel(Model):
    task: fields.OneToOneRelation[TaskModel] = fields.OneToOneField(
        "inference.TaskModel",
        related_name=False,
        on_delete=fields.NO_ACTION,
        source_field="task_id",
        primary_key=True,
    )
    task_id: UUID
    text = fields.TextField()
    input_tokens = fields.IntField()
    output_tokens = fields.IntField()
    completed_at = fields.DatetimeField()

    class Meta(Model.Meta):
        schema = "inference"
        table = "task_results"


class TaskStreamEventModel(Model):
    id = fields.IntField(primary_key=True)
    task: fields.ForeignKeyRelation[TaskModel] = fields.ForeignKeyField(
        "inference.TaskModel",
        related_name=False,
        on_delete=fields.NO_ACTION,
        source_field="task_id",
        db_index=True,
    )
    task_id: UUID
    attempt: fields.ForeignKeyRelation[AttemptModel] = fields.ForeignKeyField(
        "inference.AttemptModel",
        related_name=False,
        on_delete=fields.NO_ACTION,
        source_field="attempt_id",
    )
    attempt_id: UUID
    sequence = fields.IntField()
    event_type = fields.CharField(max_length=16)
    payload: fields.JSONField[dict[str, Any]] = fields.JSONField()
    created_at = fields.DatetimeField()

    class Meta(Model.Meta):
        schema = "inference"
        table = "task_stream_events"
        unique_together = (("task_id", "sequence"),)


class TaskFailureModel(Model):
    task: fields.OneToOneRelation[TaskModel] = fields.OneToOneField(
        "inference.TaskModel",
        related_name=False,
        on_delete=fields.NO_ACTION,
        source_field="task_id",
        primary_key=True,
    )
    task_id: UUID
    code = fields.CharField(max_length=64)
    message = fields.TextField()
    completed_at = fields.DatetimeField()

    class Meta(Model.Meta):
        schema = "inference"
        table = "task_failures"


class WorkerSessionModel(Model):
    id = fields.UUIDField(primary_key=True)
    worker_id = fields.CharField(max_length=255, db_index=True)
    deployment_revision_id: fields.UUIDField[UUID | None] = fields.UUIDField(
        null=True, db_index=True
    )
    state = fields.CharField(max_length=32)
    created_at = fields.DatetimeField()
    last_seen_at = fields.DatetimeField()

    class Meta(Model.Meta):
        schema = "inference"
        table = "worker_sessions"


class OutboxModel(Model):
    id = fields.UUIDField(primary_key=True)
    aggregate: fields.ForeignKeyRelation[TaskModel] = fields.ForeignKeyField(
        "inference.TaskModel",
        related_name=False,
        on_delete=fields.NO_ACTION,
        source_field="aggregate_id",
        db_index=True,
    )
    aggregate_id: UUID
    event_type = fields.CharField(max_length=64)
    payload = fields.TextField()
    created_at = fields.DatetimeField()
    published_at = fields.DatetimeField(null=True)
    attempt = fields.IntField()
    claim_token: fields.UUIDField[UUID | None] = fields.UUIDField(null=True)
    lease_until: fields.DatetimeField[datetime | None] = fields.DatetimeField(null=True)

    class Meta(Model.Meta):
        schema = "inference"
        table = "outbox_events"


class InboxModel(Model):
    event_id = fields.UUIDField(primary_key=True)
    received_at = fields.DatetimeField()

    class Meta(Model.Meta):
        schema = "inference"
        table = "inbox_events"
