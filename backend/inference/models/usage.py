from datetime import datetime
from uuid import UUID

from tortoise import fields
from tortoise.models import Model

from models.tasks import TaskModel


class UsageProjectionModel(Model):
    task: fields.OneToOneRelation[TaskModel] = fields.OneToOneField(
        "inference.TaskModel",
        related_name=False,
        on_delete=fields.NO_ACTION,
        source_field="task_id",
        primary_key=True,
    )
    task_id: UUID
    tenant_id = fields.UUIDField(db_index=True)
    deployment_id = fields.UUIDField(db_index=True)
    deployment_name = fields.TextField(null=True)
    accepted_at = fields.DatetimeField(db_index=True)
    is_trial = fields.BooleanField()
    charged_eur = fields.DecimalField(max_digits=24, decimal_places=12)
    input_tokens = fields.IntField()
    output_tokens = fields.IntField()
    outcome_event_id: fields.UUIDField[UUID | None] = fields.UUIDField(
        null=True, unique=True
    )
    completed_at: fields.DatetimeField[datetime | None] = fields.DatetimeField(
        null=True
    )
    failure_code: fields.CharField[str | None] = fields.CharField(
        max_length=64, null=True
    )

    class Meta(Model.Meta):
        schema = "inference"
        table = "usage_projections"
