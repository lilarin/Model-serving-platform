import functools
from json import dumps, loads
from uuid import uuid4

from tortoise import fields, migrations
from tortoise.migrations import operations as ops
from tortoise.migrations.constraints import CheckConstraint


class Migration(migrations.Migration):
    initial = True

    operations = [
        ops.CreateSchema(schema_name="billing"),
        ops.CreateModel(
            name="InboxModel",
            fields=[
                (
                    "event_id",
                    fields.UUIDField(
                        primary_key=True, default=uuid4, unique=True, db_index=True
                    ),
                ),
                ("event_type", fields.CharField(max_length=128)),
                (
                    "received_at",
                    fields.DatetimeField(auto_now=False, auto_now_add=False),
                ),
            ],
            options={
                "table": "inbox",
                "schema": "billing",
                "app": "billing",
                "pk_attr": "event_id",
            },
            bases=["Model"],
        ),
        ops.CreateModel(
            name="LedgerModel",
            fields=[
                (
                    "id",
                    fields.UUIDField(
                        primary_key=True, default=uuid4, unique=True, db_index=True
                    ),
                ),
                ("tenant_id", fields.UUIDField(db_index=True)),
                ("task_id", fields.UUIDField(null=True, db_index=True)),
                ("kind", fields.CharField(max_length=32)),
                ("amount_eur", fields.DecimalField(max_digits=24, decimal_places=12)),
                (
                    "available_delta_eur",
                    fields.DecimalField(max_digits=24, decimal_places=12),
                ),
                (
                    "reserved_delta_eur",
                    fields.DecimalField(max_digits=24, decimal_places=12),
                ),
                ("input_tokens", fields.IntField()),
                ("output_tokens", fields.IntField()),
                (
                    "created_at",
                    fields.DatetimeField(auto_now=False, auto_now_add=False),
                ),
            ],
            options={
                "table": "eur_ledger",
                "schema": "billing",
                "app": "billing",
                "pk_attr": "id",
            },
            bases=["Model"],
        ),
        ops.CreateModel(
            name="OutcomeOutboxModel",
            fields=[
                (
                    "event_id",
                    fields.UUIDField(
                        primary_key=True, default=uuid4, unique=True, db_index=True
                    ),
                ),
                ("task_id", fields.UUIDField(unique=True)),
                ("delivery_generation", fields.UUIDField()),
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
                (
                    "available_at",
                    fields.DatetimeField(auto_now=False, auto_now_add=False),
                ),
                (
                    "published_at",
                    fields.DatetimeField(null=True, auto_now=False, auto_now_add=False),
                ),
                (
                    "acknowledged_at",
                    fields.DatetimeField(null=True, auto_now=False, auto_now_add=False),
                ),
                ("lease_owner", fields.CharField(null=True, max_length=255)),
                (
                    "lease_until",
                    fields.DatetimeField(null=True, auto_now=False, auto_now_add=False),
                ),
                ("attempts", fields.IntField(default=0)),
            ],
            options={
                "table": "outcome_outbox",
                "schema": "billing",
                "app": "billing",
                "pk_attr": "event_id",
            },
            bases=["Model"],
        ),
        ops.CreateModel(
            name="RateModel",
            fields=[
                (
                    "deployment_id",
                    fields.UUIDField(
                        primary_key=True, default=uuid4, unique=True, db_index=True
                    ),
                ),
                (
                    "input_rate",
                    fields.DecimalField(
                        source_field="input_eur_per_million",
                        max_digits=20,
                        decimal_places=6,
                    ),
                ),
                (
                    "output_rate",
                    fields.DecimalField(
                        source_field="output_eur_per_million",
                        max_digits=20,
                        decimal_places=6,
                    ),
                ),
                (
                    "updated_at",
                    fields.DatetimeField(auto_now=False, auto_now_add=False),
                ),
            ],
            options={
                "table": "deployment_prices",
                "schema": "billing",
                "app": "billing",
                "pk_attr": "deployment_id",
            },
            bases=["Model"],
        ),
        ops.CreateModel(
            name="ReservationModel",
            fields=[
                (
                    "task_id",
                    fields.UUIDField(
                        primary_key=True, default=uuid4, unique=True, db_index=True
                    ),
                ),
                ("tenant_id", fields.UUIDField(db_index=True)),
                ("deployment_id", fields.UUIDField()),
                ("input_tokens", fields.IntField()),
                ("max_output_tokens", fields.IntField()),
                ("input_rate", fields.DecimalField(max_digits=20, decimal_places=6)),
                ("output_rate", fields.DecimalField(max_digits=20, decimal_places=6)),
                ("reserved_eur", fields.DecimalField(max_digits=24, decimal_places=12)),
                ("trial", fields.BooleanField()),
                ("usage_date", fields.DateField()),
                ("terminal_kind", fields.CharField(max_length=32)),
                ("charged_eur", fields.DecimalField(max_digits=24, decimal_places=12)),
                (
                    "created_at",
                    fields.DatetimeField(auto_now=False, auto_now_add=False),
                ),
            ],
            options={
                "table": "reservations",
                "schema": "billing",
                "app": "billing",
                "pk_attr": "task_id",
            },
            bases=["Model"],
        ),
        ops.CreateModel(
            name="TrialDayModel",
            fields=[
                (
                    "id",
                    fields.UUIDField(
                        primary_key=True, default=uuid4, unique=True, db_index=True
                    ),
                ),
                ("tenant_id", fields.UUIDField(db_index=True)),
                ("usage_date", fields.DateField()),
                ("request_count", fields.IntField()),
            ],
            options={
                "table": "tenant_trial_days",
                "schema": "billing",
                "app": "billing",
                "unique_together": (("tenant_id", "usage_date"),),
                "pk_attr": "id",
            },
            bases=["Model"],
        ),
        ops.CreateModel(
            name="WalletModel",
            fields=[
                (
                    "tenant_id",
                    fields.UUIDField(
                        primary_key=True, default=uuid4, unique=True, db_index=True
                    ),
                ),
                (
                    "available_eur",
                    fields.DecimalField(max_digits=24, decimal_places=12),
                ),
                ("reserved_eur", fields.DecimalField(max_digits=24, decimal_places=12)),
                (
                    "updated_at",
                    fields.DatetimeField(auto_now=False, auto_now_add=False),
                ),
            ],
            options={
                "table": "tenant_eur_wallets",
                "schema": "billing",
                "app": "billing",
                "pk_attr": "tenant_id",
            },
            bases=["Model"],
        ),
        ops.AddConstraint(
            model_name="WalletModel",
            constraint=CheckConstraint(
                check="available_eur >= 0",
                name="tenant_eur_wallets_available_eur_check",
            ),
        ),
        ops.AddConstraint(
            model_name="WalletModel",
            constraint=CheckConstraint(
                check="reserved_eur >= 0", name="tenant_eur_wallets_reserved_eur_check"
            ),
        ),
    ]
