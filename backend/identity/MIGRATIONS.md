# Identity database migrations

Identity owns the `identity` PostgreSQL schema. Apply its initial migration to
an empty schema from this directory:

```sh
uv run --locked python -m tortoise -c app.migration_config.TORTOISE_ORM migrate identity
```
