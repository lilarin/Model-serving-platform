# Catalog database migrations

Catalog owns the `catalog` PostgreSQL schema. Apply its initial migration to
an empty schema from this directory:

```sh
uv run --locked python -m tortoise -c app.migration_config.TORTOISE_ORM migrate catalog
```
