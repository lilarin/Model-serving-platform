import functools
from json import dumps, loads
from uuid import uuid4

from tortoise import fields, migrations
from tortoise.fields.base import OnDelete
from tortoise.migrations import operations as ops


class Migration(migrations.Migration):
    initial = True

    operations = [
        ops.CreateSchema(schema_name="inference"),
        ops.CreateModel(
            name="AuditEventModel",
            fields=[
                (
                    "id",
                    fields.UUIDField(
                        primary_key=True, default=uuid4, unique=True, db_index=True
                    ),
                ),
                ("tenant_id", fields.UUIDField(db_index=True)),
                ("actor_user_id", fields.UUIDField(null=True)),
                ("event_type", fields.CharField(db_index=True, max_length=64)),
                ("aggregate_id", fields.UUIDField(db_index=True)),
                (
                    "metadata_payload",
                    fields.JSONField(
                        encoder=functools.partial(dumps, separators=(",", ":")),
                        decoder=loads,
                    ),
                ),
                (
                    "created_at",
                    fields.DatetimeField(auto_now=False, auto_now_add=False),
                ),
            ],
            options={
                "table": "audit_events",
                "schema": "inference",
                "app": "inference",
                "pk_attr": "id",
            },
            bases=["Model"],
        ),
        ops.CreateModel(
            name="InboxModel",
            fields=[
                (
                    "event_id",
                    fields.UUIDField(
                        primary_key=True, default=uuid4, unique=True, db_index=True
                    ),
                ),
                (
                    "received_at",
                    fields.DatetimeField(auto_now=False, auto_now_add=False),
                ),
            ],
            options={
                "table": "inbox_events",
                "schema": "inference",
                "app": "inference",
                "pk_attr": "event_id",
            },
            bases=["Model"],
        ),
        ops.CreateModel(
            name="TaskModel",
            fields=[
                (
                    "id",
                    fields.UUIDField(
                        primary_key=True, default=uuid4, unique=True, db_index=True
                    ),
                ),
                ("tenant_id", fields.UUIDField(db_index=True)),
                ("deployment_id", fields.UUIDField(db_index=True)),
                ("deployment_revision_id", fields.UUIDField()),
                ("model_version_id", fields.UUIDField()),
                ("state", fields.CharField(db_index=True, max_length=32)),
                (
                    "input_payload",
                    fields.JSONField(
                        encoder=functools.partial(dumps, separators=(",", ":")),
                        decoder=loads,
                    ),
                ),
                (
                    "generation_payload",
                    fields.JSONField(
                        encoder=functools.partial(dumps, separators=(",", ":")),
                        decoder=loads,
                    ),
                ),
                (
                    "adapter_payload",
                    fields.JSONField(
                        encoder=functools.partial(dumps, separators=(",", ":")),
                        decoder=loads,
                    ),
                ),
                ("input_tokens", fields.IntField()),
                (
                    "created_at",
                    fields.DatetimeField(auto_now=False, auto_now_add=False),
                ),
                (
                    "snapshot",
                    fields.JSONField(
                        null=True,
                        encoder=functools.partial(dumps, separators=(",", ":")),
                        decoder=loads,
                    ),
                ),
                ("idempotency_key", fields.CharField(null=True, max_length=255)),
                (
                    "billing_operation",
                    fields.CharField(
                        default="billable", db_default="billable", max_length=16
                    ),
                ),
            ],
            options={
                "table": "tasks",
                "schema": "inference",
                "app": "inference",
                "unique_together": (("tenant_id", "idempotency_key"),),
                "pk_attr": "id",
            },
            bases=["Model"],
        ),
        ops.CreateModel(
            name="AttemptModel",
            fields=[
                (
                    "id",
                    fields.UUIDField(
                        primary_key=True, default=uuid4, unique=True, db_index=True
                    ),
                ),
                (
                    "task",
                    fields.ForeignKeyField(
                        "inference.TaskModel",
                        source_field="task_id",
                        db_index=True,
                        db_constraint=True,
                        to_field="id",
                        related_name=False,
                        on_delete=OnDelete.NO_ACTION,
                    ),
                ),
                ("worker_session_id", fields.UUIDField(db_index=True)),
                ("attempt_number", fields.IntField()),
                ("active", fields.BooleanField()),
            ],
            options={
                "table": "task_attempts",
                "schema": "inference",
                "app": "inference",
                "pk_attr": "id",
            },
            bases=["Model"],
        ),
        ops.CreateModel(
            name="OutboxModel",
            fields=[
                (
                    "id",
                    fields.UUIDField(
                        primary_key=True, default=uuid4, unique=True, db_index=True
                    ),
                ),
                (
                    "aggregate",
                    fields.ForeignKeyField(
                        "inference.TaskModel",
                        source_field="aggregate_id",
                        db_index=True,
                        db_constraint=True,
                        to_field="id",
                        related_name=False,
                        on_delete=OnDelete.NO_ACTION,
                    ),
                ),
                ("event_type", fields.CharField(max_length=64)),
                ("payload", fields.TextField(unique=False)),
                (
                    "created_at",
                    fields.DatetimeField(auto_now=False, auto_now_add=False),
                ),
                (
                    "published_at",
                    fields.DatetimeField(null=True, auto_now=False, auto_now_add=False),
                ),
                ("attempt", fields.IntField()),
                ("claim_token", fields.UUIDField(null=True)),
                (
                    "lease_until",
                    fields.DatetimeField(null=True, auto_now=False, auto_now_add=False),
                ),
            ],
            options={
                "table": "outbox_events",
                "schema": "inference",
                "app": "inference",
                "pk_attr": "id",
            },
            bases=["Model"],
        ),
        ops.CreateModel(
            name="TaskFailureModel",
            fields=[
                (
                    "task",
                    fields.OneToOneField(
                        "inference.TaskModel",
                        source_field="task_id",
                        primary_key=True,
                        db_index=True,
                        db_constraint=True,
                        to_field="id",
                        related_name=False,
                        on_delete=OnDelete.NO_ACTION,
                    ),
                ),
                ("code", fields.CharField(max_length=64)),
                ("message", fields.TextField(unique=False)),
                (
                    "completed_at",
                    fields.DatetimeField(auto_now=False, auto_now_add=False),
                ),
            ],
            options={
                "table": "task_failures",
                "schema": "inference",
                "app": "inference",
                "pk_attr": "task_id",
            },
            bases=["Model"],
        ),
        ops.CreateModel(
            name="TaskResultModel",
            fields=[
                (
                    "task",
                    fields.OneToOneField(
                        "inference.TaskModel",
                        source_field="task_id",
                        primary_key=True,
                        db_index=True,
                        db_constraint=True,
                        to_field="id",
                        related_name=False,
                        on_delete=OnDelete.NO_ACTION,
                    ),
                ),
                ("text", fields.TextField(unique=False)),
                ("input_tokens", fields.IntField()),
                ("output_tokens", fields.IntField()),
                (
                    "completed_at",
                    fields.DatetimeField(auto_now=False, auto_now_add=False),
                ),
            ],
            options={
                "table": "task_results",
                "schema": "inference",
                "app": "inference",
                "pk_attr": "task_id",
            },
            bases=["Model"],
        ),
        ops.CreateModel(
            name="TaskStreamEventModel",
            fields=[
                (
                    "id",
                    fields.IntField(
                        generated=True, primary_key=True, unique=True, db_index=True
                    ),
                ),
                (
                    "task",
                    fields.ForeignKeyField(
                        "inference.TaskModel",
                        source_field="task_id",
                        db_index=True,
                        db_constraint=True,
                        to_field="id",
                        related_name=False,
                        on_delete=OnDelete.NO_ACTION,
                    ),
                ),
                (
                    "attempt",
                    fields.ForeignKeyField(
                        "inference.AttemptModel",
                        source_field="attempt_id",
                        db_constraint=True,
                        to_field="id",
                        related_name=False,
                        on_delete=OnDelete.NO_ACTION,
                    ),
                ),
                ("sequence", fields.IntField()),
                ("event_type", fields.CharField(max_length=16)),
                (
                    "payload",
                    fields.JSONField(
                        encoder=functools.partial(dumps, separators=(",", ":")),
                        decoder=loads,
                    ),
                ),
                (
                    "created_at",
                    fields.DatetimeField(auto_now=False, auto_now_add=False),
                ),
            ],
            options={
                "table": "task_stream_events",
                "schema": "inference",
                "app": "inference",
                "unique_together": (("task_id", "sequence"),),
                "pk_attr": "id",
            },
            bases=["Model"],
        ),
        ops.CreateModel(
            name="UsageProjectionModel",
            fields=[
                (
                    "task",
                    fields.OneToOneField(
                        "inference.TaskModel",
                        source_field="task_id",
                        primary_key=True,
                        db_index=True,
                        db_constraint=True,
                        to_field="id",
                        related_name=False,
                        on_delete=OnDelete.NO_ACTION,
                    ),
                ),
                ("tenant_id", fields.UUIDField(db_index=True)),
                ("deployment_id", fields.UUIDField(db_index=True)),
                ("deployment_name", fields.TextField(null=True, unique=False)),
                (
                    "accepted_at",
                    fields.DatetimeField(
                        db_index=True, auto_now=False, auto_now_add=False
                    ),
                ),
                ("is_trial", fields.BooleanField()),
                ("charged_eur", fields.DecimalField(max_digits=24, decimal_places=12)),
                ("input_tokens", fields.IntField()),
                ("output_tokens", fields.IntField()),
                ("outcome_event_id", fields.UUIDField(null=True, unique=True)),
                (
                    "completed_at",
                    fields.DatetimeField(null=True, auto_now=False, auto_now_add=False),
                ),
                ("failure_code", fields.CharField(null=True, max_length=64)),
            ],
            options={
                "table": "usage_projections",
                "schema": "inference",
                "app": "inference",
                "pk_attr": "task_id",
            },
            bases=["Model"],
        ),
        ops.CreateModel(
            name="WorkerSessionModel",
            fields=[
                (
                    "id",
                    fields.UUIDField(
                        primary_key=True, default=uuid4, unique=True, db_index=True
                    ),
                ),
                ("worker_id", fields.CharField(db_index=True, max_length=255)),
                ("deployment_revision_id", fields.UUIDField(null=True, db_index=True)),
                ("state", fields.CharField(max_length=32)),
                (
                    "created_at",
                    fields.DatetimeField(auto_now=False, auto_now_add=False),
                ),
                (
                    "last_seen_at",
                    fields.DatetimeField(auto_now=False, auto_now_add=False),
                ),
            ],
            options={
                "table": "worker_sessions",
                "schema": "inference",
                "app": "inference",
                "pk_attr": "id",
            },
            bases=["Model"],
        ),
    ]
