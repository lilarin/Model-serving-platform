from uuid import uuid4

from tortoise import fields, migrations
from tortoise.migrations import operations as ops


class Migration(migrations.Migration):
    initial = True

    operations = [
        ops.CreateSchema(schema_name="identity"),
        ops.CreateModel(
            name="AccountModel",
            fields=[
                (
                    "id",
                    fields.UUIDField(
                        primary_key=True, default=uuid4, unique=True, db_index=True
                    ),
                ),
                ("tenant_id", fields.UUIDField(db_index=True)),
                ("email", fields.CharField(unique=True, db_index=True, max_length=320)),
                ("password_hash", fields.CharField(max_length=255)),
                ("role", fields.CharField(max_length=32)),
                (
                    "created_at",
                    fields.DatetimeField(auto_now=False, auto_now_add=False),
                ),
            ],
            options={
                "table": "accounts",
                "schema": "identity",
                "app": "identity",
                "pk_attr": "id",
            },
            bases=["Model"],
        ),
        ops.CreateModel(
            name="ApiKeyModel",
            fields=[
                (
                    "id",
                    fields.UUIDField(
                        primary_key=True, default=uuid4, unique=True, db_index=True
                    ),
                ),
                ("user_id", fields.UUIDField(db_index=True)),
                ("tenant_id", fields.UUIDField(db_index=True)),
                ("role", fields.CharField(max_length=32)),
                ("digest", fields.CharField(unique=True, db_index=True, max_length=64)),
                (
                    "expires_at",
                    fields.DatetimeField(auto_now=False, auto_now_add=False),
                ),
                (
                    "revoked_at",
                    fields.DatetimeField(null=True, auto_now=False, auto_now_add=False),
                ),
            ],
            options={
                "table": "api_keys",
                "schema": "identity",
                "app": "identity",
                "pk_attr": "id",
            },
            bases=["Model"],
        ),
    ]
