from tortoise import fields
from tortoise.models import Model


class AccountModel(Model):
    id = fields.UUIDField(primary_key=True)
    tenant_id = fields.UUIDField(db_index=True)
    email = fields.CharField(max_length=320, unique=True, db_index=True)
    password_hash = fields.CharField(max_length=255)
    role = fields.CharField(max_length=32)
    created_at = fields.DatetimeField()

    class Meta(Model.Meta):
        schema = "identity"
        table = "accounts"


class ApiKeyModel(Model):
    id = fields.UUIDField(primary_key=True)
    user_id = fields.UUIDField(db_index=True)
    tenant_id = fields.UUIDField(db_index=True)
    role = fields.CharField(max_length=32)
    digest = fields.CharField(max_length=64, unique=True, db_index=True)
    expires_at = fields.DatetimeField()
    revoked_at = fields.DatetimeField(null=True)

    class Meta(Model.Meta):
        schema = "identity"
        table = "api_keys"


class OutboxEventModel(Model):
    id = fields.UUIDField(primary_key=True)
    event_type = fields.CharField(max_length=128, db_index=True)
    payload = fields.TextField()
    occurred_at = fields.DatetimeField()
    published_at = fields.DatetimeField(null=True)
    acknowledged_at = fields.DatetimeField(null=True)
    claim_token = fields.UUIDField(null=True)
    claim_until = fields.DatetimeField(null=True)

    class Meta(Model.Meta):
        schema = "identity"
        table = "outbox_events"
