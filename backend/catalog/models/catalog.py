from uuid import UUID

from tortoise import fields
from tortoise.indexes import Index
from tortoise.models import Model


class ModelModel(Model):
    id = fields.UUIDField(primary_key=True)
    tenant_id = fields.UUIDField(db_index=True)
    name = fields.CharField(max_length=255)

    class Meta(Model.Meta):
        schema = "catalog"
        table = "models"


class ModelVersionModel(Model):
    id = fields.UUIDField(primary_key=True)
    model: fields.ForeignKeyRelation[ModelModel] = fields.ForeignKeyField(
        "catalog.ModelModel",
        related_name="versions",
        on_delete=fields.NO_ACTION,
        source_field="model_id",
        db_index=True,
    )
    model_id: UUID
    artifact_revision = fields.CharField(max_length=255)
    registry_name = fields.CharField(max_length=255)
    registry_version = fields.CharField(max_length=64)
    source_uri = fields.CharField(max_length=1024)

    class Meta(Model.Meta):
        schema = "catalog"
        table = "model_versions"


class DeploymentModel(Model):
    id = fields.UUIDField(primary_key=True)
    tenant_id = fields.UUIDField(db_index=True)
    name = fields.CharField(max_length=255)
    current_revision_id = fields.UUIDField(db_index=True)
    is_public = fields.BooleanField(default=False)

    class Meta(Model.Meta):
        schema = "catalog"
        table = "deployments"
        indexes = (Index(fields=("name",), name="idx_catalog_deployment_name"),)


class DeploymentRevisionModel(Model):
    id = fields.UUIDField(primary_key=True)
    deployment: fields.ForeignKeyRelation[DeploymentModel] = fields.ForeignKeyField(
        "catalog.DeploymentModel",
        related_name="revisions",
        on_delete=fields.NO_ACTION,
        source_field="deployment_id",
        db_index=True,
    )
    deployment_id: UUID
    model_version: fields.ForeignKeyRelation[ModelVersionModel] = (
        fields.ForeignKeyField(
            "catalog.ModelVersionModel",
            related_name="deployment_revisions",
            on_delete=fields.NO_ACTION,
            source_field="model_version_id",
            db_index=True,
        )
    )
    model_version_id: UUID
    max_input_characters = fields.IntField()
    max_output_tokens = fields.IntField()
    max_temperature = fields.FloatField()
    capabilities: fields.JSONField[dict[str, bool]] = fields.JSONField()
    adapter_support = fields.CharField(max_length=32)
    concurrency_limit = fields.IntField()

    class Meta(Model.Meta):
        schema = "catalog"
        table = "deployment_revisions"


class ModelRuntimeInstanceModel(Model):
    deployment_revision: fields.OneToOneRelation[DeploymentRevisionModel] = (
        fields.OneToOneField(
            "catalog.DeploymentRevisionModel",
            related_name="runtime_instance",
            on_delete=fields.NO_ACTION,
            source_field="deployment_revision_id",
            primary_key=True,
        )
    )
    deployment_revision_id: UUID
    runtime_name = fields.CharField(max_length=63)
    service_name = fields.CharField(max_length=63)
    endpoint = fields.CharField(max_length=512)
    enabled = fields.BooleanField()
    replicas = fields.IntField()
    gpu_memory_utilization = fields.FloatField()
    gpu_memory_bytes: fields.IntField[int | None] = fields.BigIntField(null=True)
    rollout_previous_replicas: fields.IntField[int | None] = fields.IntField(null=True)
    rollout_previous_gpu_memory_bytes: fields.IntField[int | None] = fields.BigIntField(
        null=True
    )
    state = fields.CharField(max_length=32)
    error_message = fields.TextField(null=True)
    updated_at = fields.DatetimeField()

    class Meta(Model.Meta):
        schema = "catalog"
        table = "model_runtime_instances"
