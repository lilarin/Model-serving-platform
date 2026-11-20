# Billing database migrations

From `backend/billing`, set `PLATFORM_BILLING_DATABASE_URL` to the PostgreSQL
database and apply the initial migration to an empty billing schema.

```sh
uv run --locked python -m tortoise migrate billing
```

Billing owns its seven tables in the `billing` schema. The shared migration
recorder tracks this service under the app label `billing`.
