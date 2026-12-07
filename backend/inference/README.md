# Inference

Inference exposes the tenant-scoped trial endpoint and runs model-generation
workers. The API and workers are separate processes built from the same image:
the API handles HTTP and RabbitMQ replies, while workers consume generation
requests and call the model runtime. Serving owns the OpenAI-compatible API.

## HTTP route

- `POST /api/v1/tasks/try` submits a tenant-scoped trial request and waits for
  its result.

Serving publishes generation requests to RabbitMQ. A worker reserves usage
through Billing, calls the selected model runtime, then settles or releases the
reservation. RabbitMQ carries durable requests and temporary replies. PostgreSQL
stores usage metadata and token counts, not prompts or generated output.

## Run

Start the HTTP API with `python main.py`. Start a worker with
`python main.py worker`. Kubernetes runs these as separate Deployments so each
can be scaled independently. The API starts one temporary reply queue and
correlation consumer per process; workers consume the durable request queue.

## Configuration and data

Settings load the repository-root `.env` and process environment. The API uses
Identity, Catalog, RabbitMQ, and Redis. Workers use Billing, RabbitMQ, and the
model runtime. Inference owns no database schema or migrations; Billing stores
usage metadata and token counts for reporting and billing.
