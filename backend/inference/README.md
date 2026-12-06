# Inference

Inference validates requests and resolves the deployment through Catalog, then
sends work to its RabbitMQ consumer. A temporary reply queue carries the
synchronous result or streamed SSE deltas back to the request. The consumer calls
the selected model runtime and uses Billing reserve, settle, and release
operations. Billing stores usage metadata and token counts; prompts and generated
output are not persisted. Inference has no task database or Redis dependency.

## HTTP routes

- `POST /api/v1/tasks/try` runs a tenant-scoped trial request.
- `GET /api/v1/models` returns the tenant-scoped ready deployment directory
  from Catalog in the OpenAI list shape.
- `POST /api/v1/chat/completions` handles OpenAI-compatible chat completions.
  Streaming requests forward consumer deltas as SSE over the temporary reply
  queue.

Chat completion resolves the requested model through Catalog before sending the
request to the worker. Inference does not read Catalog tables or fabricate a
model list.

## Runtime configuration

Settings load the repository-root `.env` and process environment. RabbitMQ URL,
internal credential, HTTP host/port, debug mode, CORS origins, and request
timeouts come from deployment configuration. Inference uses RabbitMQ request
messages and temporary reply queues. The API lifespan starts and stops the
consumer; RabbitMQ redelivers messages when processing fails. Redis is not used
for inference. Start the service with `python main.py`.

## Migrations

Inference owns no database schema or migrations. Billing stores usage metadata
and token counts for reporting and billing; it does not store prompt or output
content.
