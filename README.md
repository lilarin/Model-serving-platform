# Model Serving Platform

A self-hosted platform for running language models and making them available to applications through an
OpenAI-compatible API.

## Contents

- [What you can do](#what-you-can-do)
- [A typical workflow](#a-typical-workflow)
- [Use the API](#use-the-api)
- [Run locally](#run-locally)
- [Technology](#technology)
- [Data and current limits](#data-and-current-limits)

---

## What you can do

- Run model deployments and control whether they are available to users.
- Set deployment resources and input/output token prices.
- Create API keys for applications and call models with an OpenAI-compatible client.
- Stream chat completions when the selected deployment supports streaming.
- Review usage, request history, costs, and account balance in the workspace.
- Manage model availability, pricing, and workspace balances from the administrative interface.

## A typical workflow

1. **An administrator prepares a model.** The administrator configures its runtime resources and token prices, then
   enables the deployment when its runtime is ready.
2. **A workspace user gets access.** The user signs in, creates an API key, and chooses a model from the deployments
   available to the workspace.
3. **An application sends requests.** It uses the API key with the OpenAI-compatible `/v1` endpoints. The user can also
   try an available model in the workspace.
4. **Usage is visible.** The workspace shows requests, token counts, costs, and billing activity.

New self-registered accounts receive the `CLIENT` role. Administrative actions require an `ADMIN` account. The
repository does not currently document a command for bootstrapping the first administrator account.

## Use the API

The API key is sent as a Bearer token. List models available to that key:

```bash
curl http://platform.test/v1/models \
  -H "Authorization: Bearer YOUR_API_KEY"
```

Use a model ID returned by that endpoint to create a chat completion:

```bash
curl http://platform.test/v1/chat/completions \
  -H "Authorization: Bearer YOUR_API_KEY" \
  -H "Content-Type: application/json" \
  -d '{
    "model": "MODEL_ID_FROM_V1_MODELS",
    "messages": [{"role": "user", "content": "Hello"}],
    "max_completion_tokens": 128,
    "stream": false
  }'
```

Set `"stream": true` to receive a streamed response when the deployment supports it. The API currently exposes
`GET /v1/models` and `POST /v1/chat/completions` for model access.

## Run locally

The local setup targets **Windows, Docker Desktop, and a separate k3d Kubernetes cluster**. It does not use Docker
Desktop’s built-in Kubernetes cluster.

### Requirements

- Windows with Docker Desktop running its Linux container engine.
- PowerShell 7 or later, Docker CLI, and `kubectl`.
- An NVIDIA GPU for model inference in the local Kubernetes cluster.
- Administrator access when setting up the local hostname and port forwarding.

The launcher downloads its pinned k3d executable into the ignored `.tools/` directory when it is missing.

### Start

From the repository root, create the local environment file:

```powershell
Copy-Item .env.example .env
```

Replace the example credentials in `.env` with local values. Review `infrastructure/local/settings.psd1` for the
machine-specific hostname, cluster, ingress, and GPU settings. Keep `.env` private; it contains credentials.

Build the images and start the platform:

```powershell
./scripts/kubernetes.ps1 Up
```

Check status or stop the cluster and workloads with:

```powershell
./scripts/kubernetes.ps1 Status
./scripts/kubernetes.ps1 Stop
```

With the default local settings and `DEBUG=true`, the local interface uses `http://platform.test`. The startup flow
configures the Windows hosts entry and port forwarding and may request an elevated PowerShell session.

`Up` creates the configured k3d cluster if needed, builds and imports the local images, and deploys the workloads. A
running web interface does not mean a model is ready: an administrator must enable a deployment whose runtime is
available.

## Technology

| Area                         | Technologies                                |
|------------------------------|---------------------------------------------|
| Web interface                | React, TypeScript, Vite                     |
| Application APIs             | Python, FastAPI                             |
| Persistent application data  | PostgreSQL                                  |
| Messaging                    | RabbitMQ                                    |
| Model operations             | Kubernetes, vLLM-compatible runtime, MLflow |
| Local routing and monitoring | Traefik, Prometheus, Grafana                |

## Data and current limits

- PostgreSQL stores platform records such as accounts, usage, and billing data. It does not store inference prompts or
  generated text.
- Inference requests are sent as persistent messages through durable RabbitMQ queues. A prompt can remain in the broker
  while waiting for processing, retry, or acknowledgement. Responses use a temporary reply queue.
- The platform does not currently use Redis.
- GPU inference in the k3d cluster has not been verified end to end. It depends on GPU passthrough, the NVIDIA device
  plugin, available VRAM, and a ready model deployment. The launcher does not switch to CPU as a fallback.
- The NVIDIA device plugin advertises physical GPUs without time-slicing. Model replicas that request more GPUs than are
  available remain pending.
- The local scripts and example credentials are for development. The project does not claim production readiness, high
  availability, or production security guarantees.

---

[Back to top](#model-serving-platform)
