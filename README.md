# Model Serving Platform

A self-hosted platform for running language models and making them available to applications through an
OpenAI-compatible API.

## Contents

- [What you can do](#what-you-can-do)
- [A typical workflow](#a-typical-workflow)
- [Architecture](#architecture)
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

New accounts receive the `CLIENT` role. Administrative features require an existing `ADMIN` account; signing up does not create one.

## Architecture

- [Identity](backend/identity/) owns accounts, workspace identity, roles, and API-key issuance and validation.
- [Catalog](backend/catalog/) owns registered model versions, deployments, runtime settings, and deployment
  availability. Its HTTP API and Kubernetes runtime reconciler run as separate workloads.
- [Billing](backend/billing/) owns token rates, workspace wallets, reservations, usage records, and settlement.
- [Serving](backend/serving/) owns the OpenAI-compatible API, validates model requests, and coordinates Identity,
  Catalog, Billing, and Inference over their service APIs and RabbitMQ.
- [Inference](backend/inference/) exposes the trial request API and runs RabbitMQ workers that call the model runtime
  and reserve, settle, or release usage through Billing. Its API and worker use the same image in separate workloads.

```mermaid
flowchart LR
    UI[Web UI]
    SDK[Client SDK]
    Ingress[Traefik Ingress]
    Web[Frontend]
    Identity[Identity]
    CatalogAPI[Catalog API]
    CatalogReconciler[Catalog runtime reconciler]
    Billing[Billing]
    Serving[Serving API]
    InferenceAPI[Inference API]
    InferenceWorker[Inference worker]
    Rabbit[(RabbitMQ)]
    Postgres[(PostgreSQL)]
    Runtime[Model runtime]
    MLflow[MLflow registry]

    UI -->|HTTP| Ingress
    SDK -->|OpenAI-compatible /v1/models and /v1/chat/completions| Ingress
    Ingress -->|/| Web
    Ingress -->|shared request limits| Redis[(Redis)]
    Serving -->|workspace API request limit| Redis
    InferenceAPI -->|workspace API request limit| Redis
    Billing -->|pricing cache| Redis
    Ingress -->|/v1/*| Serving
    Ingress -->|/api/v1/auth/* and /api/v1/api-keys| Identity
    Ingress -->|/api/v1/deployments* and /api/v1/admin/model-runtimes*| CatalogAPI
    Ingress -->|/api/v1/billing/*, /api/v1/pricing, /api/v1/admin/rates, /api/v1/admin/tenant-wallets, /api/v1/admin/tenants/*, /api/v1/admin/deployments/*/rate| Billing
    Ingress -->|/api/v1/tasks/try and /api/v1/docs| InferenceAPI
    Serving -->|API-key resolution| Identity
    Serving -->|deployments, snapshots, tokenization| CatalogAPI
    Serving -->|published rates for /v1/models| Billing
    Serving <-->|persistent request, temporary reply queue| Rabbit
    InferenceAPI -->|API-key resolution| Identity
    InferenceAPI -->|deployment validation, tokenization| CatalogAPI
    InferenceAPI <-->|trial request and reply| Rabbit
    Rabbit -->|generation request| InferenceWorker
    InferenceWorker -->|reserve, settle, release| Billing
    InferenceWorker -->|generation| Runtime
    CatalogAPI -->|admin identity checks| Identity
    CatalogReconciler -->|reads desired runtime state| Postgres
    CatalogReconciler -->|deployment lifecycle| Runtime
    CatalogReconciler --> MLflow
    Billing -->|tenant lookup| Identity
    Billing -->|deployment rates and directory| CatalogAPI
    Identity --> Postgres
    CatalogAPI --> Postgres
    CatalogReconciler --> Postgres
    Billing --> Postgres
```

### A paid inference request

```mermaid
sequenceDiagram
    participant Client as SDK / client
    participant T as Traefik
    participant S as Serving
    participant ID as Identity
    participant C as Catalog
    participant Q as RabbitMQ
    participant W as Inference worker
    participant B as Billing
    participant M as Model runtime

    Client->>T: POST /v1/chat/completions (Bearer API key)
    T->>S: Route /v1/*
    S->>ID: Resolve API key (rate-limit middleware)
    ID-->>S: Tenant identity
    S->>C: Resolve deployment, snapshot, and input tokens
    C-->>S: Deployment data and token count
    S->>Q: Publish persistent request with reply_to and correlation_id
    Q->>W: Deliver request
    W->>B: Reserve maximum estimated charge
    alt Reservation rejected
        B-->>W: Reject (no generation)
        W-->>Q: Error reply
        Q-->>S: Correlated error
        S-->>Client: API error
    else Reservation accepted
        B-->>W: Reservation confirmed
        W->>M: Generate completion
        opt stream=true
            M-->>W: Token deltas
            W-->>Q: Temporary reply queue: deltas
            Q-->>S: Stream deltas
            S-->>Client: SSE chunks (before settlement)
        end
        alt Generation succeeds
            M-->>W: Completion and actual token usage
            W->>B: Settle actual usage and release unused reservation
            B-->>W: Settlement confirmed
            W-->>Q: Completed reply
            Q-->>S: Correlated completion
            S-->>Client: Completion response
        else Generation fails
            M-->>W: Generation error
            W->>B: Release reservation
            B-->>W: Reservation released
            W-->>Q: Error reply
            alt stream=false
                Q-->>S: Correlated error
                S-->>Client: API error
            else stream=true
                Q-->>S: Correlated error
                S-->>Client: OpenAI-formatted SSE error and [DONE]
            end
        end
    end
```

## Use the API

Traefik limits incoming HTTP requests by the source IP it sees. The OpenAI-compatible `/v1` routes
share one allowance. The website, dashboard, assets, and browser API share a separate allowance.
Redis holds the token buckets across ingress replicas. Clients behind the same NAT or local port proxy
can share an allowance. Each stream counts once, when it opens.

An ingress limit returns HTTP `429` with `Retry-After` before the request reaches the application.
Clients should check the status and header before parsing the response body. Configure the refill
rates and burst sizes in [local settings](infrastructure/local/settings.psd1).

After resolving a valid Bearer credential, Serving and Inference apply a shared Redis request limit per
workspace to authenticated HTTP requests they handle. The allowance is shared across API keys and replicas.
Unauthenticated health, docs, and metrics requests do not consume it. A rejected request returns
HTTP `429` with `Retry-After`; Inference uses the uniform error body, while Serving uses the
OpenAI-compatible error body for SDK clients.

Billing uses FastAPI Cache with shared Redis storage for public pricing responses. The cache uses
the configured short TTL of 15 seconds.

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
- Administrator access when setting up the local hostnames and ingress port forwarding.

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

Grafana is deployed with the platform and is available at `http://grafana.platform.test`. The local hostname setup
adds both `platform.test` and `grafana.platform.test` to the Windows hosts file. Sign in as `admin`;
the Grafana administrator password is the value of `GRAFANA_ADMIN_PASSWORD` in the local `.env` file. Prometheus is
provisioned automatically as Grafana's default data source, together with the platform dashboard.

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
- GPU inference in the k3d cluster has not been verified end to end. It depends on GPU passthrough, the NVIDIA device
  plugin, available VRAM, and a ready model deployment. The launcher does not switch to CPU as a fallback.
- Model Pods do not reserve a fixed `nvidia.com/gpu` share: NVIDIA's device plugin exposes the node GPUs to them, while
  Catalog's aggregate VRAM budget check controls model admission. This lets the configured VRAM allocations determine
  how many replicas can run instead of an arbitrary device-plugin share count.
- The local scripts and example credentials are for development. The project does not claim production readiness, high
  availability, or production security guarantees.

---

[Back to top](#model-serving-platform)
