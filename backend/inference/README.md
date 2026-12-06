# Inference

Inference validates requests and resolves the deployment through Catalog, then
publishes the request payload to RabbitMQ as a persistent message. Durable
request, retry, and dead-letter queues carry the message; its payload can remain
in the broker while awaiting processing or acknowledgement. A temporary reply
queue carries the synchronous result or streamed SSE deltas back to the request.
The consumer calls the selected model runtime and uses Billing reserve, settle,
and release operations. PostgreSQL stores usage metadata and token counts, not
prompts or generated output. Inference has no task database or Redis dependency.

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

Settings load the repository-root `.env` and process environment. The required
environment settings are `RABBITMQ_URL`, `INTERNAL_AUTH_SECRET`,
`INFERENCE_HOST`, and the shared `DEBUG` flag. The listener port and request,
retry, and attempt limits use application defaults unless overridden in the
process environment. CORS is permissive only when `DEBUG=true`; it has no
separate origins setting. The API lifespan starts and stops the consumer.
Unacknowledged requests may be retried and eventually routed to the durable
dead-letter queue according to the configured retry policy. Redis is not used
for inference. Start the service with `python main.py`.

## Migrations

Inference owns no database schema or migrations. Billing stores usage metadata
and token counts for reporting and billing; it does not store prompt or output
content.
