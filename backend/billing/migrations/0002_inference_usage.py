from uuid import uuid4

from tortoise import fields, migrations
from tortoise.migrations import operations as ops


class Migration(migrations.Migration):
    operations = [
        ops.CreateModel(
            name="UsageRequestModel",
            fields=[
                (
                    "task_id",
                    fields.UUIDField(
                        primary_key=True, default=uuid4, unique=True, db_index=True
                    ),
                ),
                ("tenant_id", fields.UUIDField(db_index=True)),
                ("deployment_id", fields.UUIDField(db_index=True)),
                ("deployment_name", fields.CharField(max_length=255)),
                ("accepted_at", fields.DatetimeField(db_index=True)),
                ("completed_at", fields.DatetimeField(null=True)),
                ("status", fields.CharField(max_length=16)),
                ("input_tokens", fields.IntField(default=0)),
                ("output_tokens", fields.IntField(default=0)),
                ("charged_eur", fields.DecimalField(max_digits=24, decimal_places=12)),
                ("trial", fields.BooleanField()),
            ],
            options={
                "table": "inference_usage",
                "schema": "billing",
                "app": "billing",
                "pk_attr": "task_id",
            },
            bases=["Model"],
        ),
    ]
