import functools
from json import dumps, loads
from uuid import uuid4

from tortoise import fields, migrations
from tortoise.fields.base import OnDelete
from tortoise.migrations import operations as ops


class Migration(migrations.Migration):
    initial = True

    operations = [
        ops.CreateSchema(schema_name="catalog"),
        ops.CreateModel(
            name="DeploymentModel",
            fields=[
                (
                    "id",
                    fields.UUIDField(
                        primary_key=True, default=uuid4, unique=True, db_index=True
                    ),
                ),
                ("tenant_id", fields.UUIDField(db_index=True)),
                ("name", fields.CharField(max_length=255)),
                ("current_revision_id", fields.UUIDField(db_index=True)),
                ("is_public", fields.BooleanField(default=False)),
            ],
            options={
                "table": "deployments",
                "schema": "catalog",
                "app": "catalog",
                "pk_attr": "id",
            },
            bases=["Model"],
        ),
        ops.CreateModel(
            name="ModelModel",
            fields=[
                (
                    "id",
                    fields.UUIDField(
                        primary_key=True, default=uuid4, unique=True, db_index=True
                    ),
                ),
                ("tenant_id", fields.UUIDField(db_index=True)),
                ("name", fields.CharField(max_length=255)),
            ],
            options={
                "table": "models",
                "schema": "catalog",
                "app": "catalog",
                "pk_attr": "id",
            },
            bases=["Model"],
        ),
        ops.CreateModel(
            name="ModelVersionModel",
            fields=[
                (
                    "id",
                    fields.UUIDField(
                        primary_key=True, default=uuid4, unique=True, db_index=True
                    ),
                ),
                (
                    "model",
                    fields.ForeignKeyField(
                        "catalog.ModelModel",
                        source_field="model_id",
                        db_index=True,
                        db_constraint=True,
                        to_field="id",
                        related_name="versions",
                        on_delete=OnDelete.NO_ACTION,
                    ),
                ),
                ("artifact_revision", fields.CharField(max_length=255)),
                ("registry_name", fields.CharField(max_length=255)),
                ("registry_version", fields.CharField(max_length=64)),
                ("source_uri", fields.CharField(max_length=1024)),
            ],
            options={
                "table": "model_versions",
                "schema": "catalog",
                "app": "catalog",
                "pk_attr": "id",
            },
            bases=["Model"],
        ),
        ops.CreateModel(
            name="DeploymentRevisionModel",
            fields=[
                (
                    "id",
                    fields.UUIDField(
                        primary_key=True, default=uuid4, unique=True, db_index=True
                    ),
                ),
                (
                    "deployment",
                    fields.ForeignKeyField(
                        "catalog.DeploymentModel",
                        source_field="deployment_id",
                        db_index=True,
                        db_constraint=True,
                        to_field="id",
                        related_name="revisions",
                        on_delete=OnDelete.NO_ACTION,
                    ),
                ),
                (
                    "model_version",
                    fields.ForeignKeyField(
                        "catalog.ModelVersionModel",
                        source_field="model_version_id",
                        db_index=True,
                        db_constraint=True,
                        to_field="id",
                        related_name="deployment_revisions",
                        on_delete=OnDelete.NO_ACTION,
                    ),
                ),
                ("max_input_characters", fields.IntField()),
                ("max_output_tokens", fields.IntField()),
                ("max_temperature", fields.FloatField()),
                (
                    "capabilities",
                    fields.JSONField(
                        encoder=functools.partial(dumps, separators=(",", ":")),
                        decoder=loads,
                    ),
                ),
                ("adapter_support", fields.CharField(max_length=32)),
                ("concurrency_limit", fields.IntField()),
            ],
            options={
                "table": "deployment_revisions",
                "schema": "catalog",
                "app": "catalog",
                "pk_attr": "id",
            },
            bases=["Model"],
        ),
        ops.CreateModel(
            name="ModelRuntimeInstanceModel",
            fields=[
                (
                    "deployment_revision",
                    fields.OneToOneField(
                        "catalog.DeploymentRevisionModel",
                        source_field="deployment_revision_id",
                        primary_key=True,
                        db_index=True,
                        db_constraint=True,
                        to_field="id",
                        related_name="runtime_instance",
                        on_delete=OnDelete.NO_ACTION,
                    ),
                ),
                ("runtime_name", fields.CharField(max_length=63)),
                ("service_name", fields.CharField(max_length=63)),
                ("endpoint", fields.CharField(max_length=512)),
                ("enabled", fields.BooleanField()),
                ("replicas", fields.IntField()),
                ("gpu_memory_utilization", fields.FloatField()),
                ("gpu_memory_bytes", fields.BigIntField(null=True)),
                ("rollout_previous_replicas", fields.IntField(null=True)),
                ("rollout_previous_gpu_memory_bytes", fields.BigIntField(null=True)),
                ("state", fields.CharField(max_length=32)),
                ("error_message", fields.TextField(null=True, unique=False)),
                (
                    "updated_at",
                    fields.DatetimeField(auto_now=False, auto_now_add=False),
                ),
            ],
            options={
                "table": "model_runtime_instances",
                "schema": "catalog",
                "app": "catalog",
                "pk_attr": "deployment_revision_id",
            },
            bases=["Model"],
        ),
    ]
