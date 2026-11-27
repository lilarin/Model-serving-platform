# Inference

Inference owns task acceptance, reservation intents, task state, generation,
results and terminal outbox events. Requests are reserved through Billing
before they enter the Redis-backed ARQ queue. Workers use the immutable Catalog
snapshot stored with each task and call the ready model runtime selected by
that snapshot. Successful and failed tasks retain the existing settle/release
outbox flow.

## HTTP routes

- `POST /api/v1/tasks` accepts an idempotent asynchronous task.
- `GET /api/v1/tasks/{task_id}` returns task state scoped to the authenticated
  tenant.
- `POST /v1/chat/completions` uses the same durable task and billing path. A
  streaming request sends vLLM token deltas through Inference-owned database
  stream events; Redis Pub/Sub wakes API replicas, while PostgreSQL remains the
  event source of truth. A failed stream is not retried after a token has been
  persisted, avoiding duplicate or contradictory output. Client disconnects
  do not cancel the accepted worker task.

`GET /v1/models` returns the tenant-scoped ready deployment directory from
Catalog in the OpenAI list shape. Each model `id` is the deployment name and
`deployment_id` carries its UUID. Chat completion resolves that exact model name
through the same Catalog directory before accepting the task. Inference does
not read Catalog tables or fabricate a model list.

## Runtime configuration

Settings load the repository-root `.env` and process environment. Database and
service URLs, the internal credential, HTTP host/port, debug mode and CORS
origins have explicit aliases. The worker uses its runtime hostname as its
session identity. ARQ runs `src.tasks.worker.process_task`; PostgreSQL remains
the source of task state and results, while the outbox reliably enqueues work.
`PLATFORM_INFERENCE_WORKER_JOB_TIMEOUT_SECONDS` sets the maximum runtime for a
single queued task, including streamed generation.

## Migrations

Inference owns its tables in the PostgreSQL `inference` schema. Tortoise manages
the service's migration history independently from the other services.

For a clean database, from `backend/inference`, set
`PLATFORM_INFERENCE_DATABASE_URL` and run:

```powershell
uv run --locked python -m tortoise -c app.migration_config.TORTOISE_ORM migrate inference
```

This initializes the current schema from scratch; it does not convert an
existing Alembic database or preserve its data.
