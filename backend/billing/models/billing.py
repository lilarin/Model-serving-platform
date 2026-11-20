from tortoise import fields
from tortoise.migrations.constraints import CheckConstraint
from tortoise.models import Model


class WalletModel(Model):
    tenant_id = fields.UUIDField(primary_key=True)
    available_eur = fields.DecimalField(max_digits=24, decimal_places=12)
    reserved_eur = fields.DecimalField(max_digits=24, decimal_places=12)
    updated_at = fields.DatetimeField()

    class Meta(Model.Meta):
        schema = "billing"
        table = "tenant_eur_wallets"
        constraints = (
            CheckConstraint(
                "available_eur >= 0", name="tenant_eur_wallets_available_eur_check"
            ),
            CheckConstraint(
                "reserved_eur >= 0", name="tenant_eur_wallets_reserved_eur_check"
            ),
        )


class RateModel(Model):
    deployment_id = fields.UUIDField(primary_key=True)
    input_rate = fields.DecimalField(
        max_digits=20, decimal_places=6, source_field="input_eur_per_million"
    )
    output_rate = fields.DecimalField(
        max_digits=20, decimal_places=6, source_field="output_eur_per_million"
    )
    updated_at = fields.DatetimeField()

    class Meta(Model.Meta):
        schema = "billing"
        table = "deployment_prices"


class ReservationModel(Model):
    task_id = fields.UUIDField(primary_key=True)
    tenant_id = fields.UUIDField(db_index=True)
    deployment_id = fields.UUIDField()
    input_tokens = fields.IntField()
    max_output_tokens = fields.IntField()
    input_rate = fields.DecimalField(max_digits=20, decimal_places=6)
    output_rate = fields.DecimalField(max_digits=20, decimal_places=6)
    reserved_eur = fields.DecimalField(max_digits=24, decimal_places=12)
    trial = fields.BooleanField()
    usage_date = fields.DateField()
    terminal_kind = fields.CharField(max_length=32)
    charged_eur = fields.DecimalField(max_digits=24, decimal_places=12)
    created_at = fields.DatetimeField()

    class Meta(Model.Meta):
        schema = "billing"
        table = "reservations"


class TrialDayModel(Model):
    id = fields.UUIDField(primary_key=True)
    tenant_id = fields.UUIDField(db_index=True)
    usage_date = fields.DateField()
    request_count = fields.IntField()

    class Meta(Model.Meta):
        schema = "billing"
        table = "tenant_trial_days"
        unique_together = (("tenant_id", "usage_date"),)


class LedgerModel(Model):
    id = fields.UUIDField(primary_key=True)
    tenant_id = fields.UUIDField(db_index=True)
    task_id = fields.UUIDField(null=True, db_index=True)
    kind = fields.CharField(max_length=32)
    amount_eur = fields.DecimalField(max_digits=24, decimal_places=12)
    available_delta_eur = fields.DecimalField(max_digits=24, decimal_places=12)
    reserved_delta_eur = fields.DecimalField(max_digits=24, decimal_places=12)
    input_tokens = fields.IntField()
    output_tokens = fields.IntField()
    created_at = fields.DatetimeField()

    class Meta(Model.Meta):
        schema = "billing"
        table = "eur_ledger"


class InboxModel(Model):
    event_id = fields.UUIDField(primary_key=True)
    event_type = fields.CharField(max_length=128)
    received_at = fields.DatetimeField()

    class Meta(Model.Meta):
        schema = "billing"
        table = "inbox"


class OutcomeOutboxModel(Model):
    event_id = fields.UUIDField(primary_key=True)
    task_id = fields.UUIDField(unique=True)
    delivery_generation = fields.UUIDField()
    payload = fields.JSONField[dict[str, object]]()
    created_at = fields.DatetimeField()
    available_at = fields.DatetimeField()
    published_at = fields.DatetimeField(null=True)
    acknowledged_at = fields.DatetimeField(null=True)
    lease_owner = fields.CharField(max_length=255, null=True)
    lease_until = fields.DatetimeField(null=True)
    attempts = fields.IntField(default=0)

    class Meta(Model.Meta):
        schema = "billing"
        table = "outcome_outbox"
