# Model Serving Platform

A platform for operating language-model deployments and serving them to client applications through an OpenAI-compatible API. It brings model access, API keys, usage records, billing, and administrative controls into one web product.

> This repository demonstrates a working platform concept, not a production-ready hosted service. Available models and inference depend on the local Kubernetes and GPU environment.

## Contents

- [What it does](#what-it-does)
- [How a request flows](#how-a-request-flows)
- [Technology](#technology)
- [Run locally](#run-locally)
- [Configuration](#configuration)
- [Known limits](#known-limits)

## What it does

### For workspace users

- Browse deployments available to the workspace and send trial requests.
- Create, inspect, and revoke application API keys.
- Call available models with an OpenAI-compatible client, including streaming chat completions where the selected deployment supports streaming.
- Review request history, token usage, costs, account balance, and billing activity.

### For administrators

- Configure model runtime settings and control which deployments are ready for use.
- Publish input and output token prices.
- Review workspace accounts and manage their balances.

The web application includes the landing page, documentation, pricing, sign-in, and workspace views for deployments, API keys, usage, billing, and model runtimes.

## How a request flows

```mermaid
flowchart LR
    Client[Client application] -->|OpenAI-compatible /v1 API| Serving[Serving]
    Browser[Web console] -->|Platform API| Identity[Identity]
    Browser --> Billing[Billing]
    Browser --> Catalog[Catalog]
    Browser --> Inference[Inference]
    Serving --> Identity
    Serving --> Catalog
    Serving --> Billing
    Serving -->|OpenAI-compatible request and SSE response| Inference
    Inference -->|request| RabbitMQ[(RabbitMQ)]
    Identity -->|publish service events| RabbitMQ
    RabbitMQ -->|request| Worker[Inference worker]
    Worker -->|reply and SSE deltas| RabbitMQ
    RabbitMQ -->|temporary reply queue| Inference
    Worker -->|reserve / settle / release| Billing
    Worker -->|model generation| Runtime[Model runtime]
    Catalog -->|deployment lifecycle| Runtime
    Catalog --> Registry[MLflow]
    Ingress[Traefik Ingress] --> Browser
    Ingress --> Serving
    Ingress --> Identity
    Ingress --> Billing
    Ingress --> Catalog
    Ingress --> Inference
```

Serving proxies OpenAI-compatible requests to Inference, including streamed SSE responses. Inference publishes each request payload to RabbitMQ as a persistent message. RabbitMQ carries it through durable request, retry, and dead-letter queues; the payload can remain in the broker while awaiting processing or acknowledgement. The reply queue is temporary and carries the synchronous result or SSE deltas. PostgreSQL stores billing metadata and token counts, not prompts or generated output. The platform does not use Redis; RabbitMQ handles request/reply messaging and domain events. The web console uses the platform APIs for account and administrative workflows.

## Technology

| Area | Main technologies |
| --- | --- |
| Web console | React, TypeScript, Vite |
| Backend services | Python 3.12, FastAPI, Pydantic, Tortoise ORM |
| Data and messaging | PostgreSQL, RabbitMQ request/reply and domain events |
| Model operations | Kubernetes, vLLM-compatible runtime, MLflow |
| Local routing and monitoring | Traefik Ingress, Prometheus, Grafana |

## Run locally

The included local setup targets **Windows with Docker Desktop as the Docker engine and a separate k3d Kubernetes cluster**. The pre-existing Docker Desktop Kubernetes cluster and its data are left untouched. Model serving requires NVIDIA GPU access in the k3d node; the GPU path is not yet verified end to end.

### Requirements

- Windows, Docker Desktop with its Linux container engine, Docker CLI, and an NVIDIA GPU.
- PowerShell 7 or later and `kubectl`. The launch script downloads the pinned `k3d` version into the ignored project-local `.tools/` directory when needed.
- The local `.env` contains credentials, database connection settings, HTTP listener hosts, and the shared debug flag. Machine-specific hostname/GPU settings and image/tool versions are tracked in the project infrastructure configuration.
- Administrator access for the optional local hostname setup, which edits the Windows hosts file and configures a port proxy.

### Start the platform

From the repository root, create the local environment file:

```powershell
Copy-Item .env.example .env
```

Edit `.env` and replace each `replace-with-...` value with a local secret. Set the hostname, ingress port, cluster name, and GPU-specific settings for this machine in `infrastructure/local/settings.psd1`. Keep `.env` local; it contains credentials.

Build the images and start the Kubernetes workloads:

```powershell
./scripts/kubernetes.ps1 Up
```

`Up` creates the named k3d GPU cluster if it does not exist, then builds/imports local images and deploys the platform. `Start` starts the existing cluster and workloads. The standalone cluster lifecycle is also available:

```powershell
./scripts/cluster.ps1 Status
./scripts/cluster.ps1 Stop
```

Check workload status:

```powershell
./scripts/kubernetes.ps1 Status
```

To use the configured hostname without typing a port, open an **elevated PowerShell** and run:

```powershell
./scripts/local-hostname.ps1
```

The script prints the local HTTP address after it updates the hosts file and forwards port 80 to the configured Kubernetes Ingress NodePort. If you skip this step, use the configured hostname with the ingress NodePort from `infrastructure/local/settings.psd1`.

When `DEBUG=true`, `scripts/kubernetes.ps1 Start` configures the local hostname and prints the portless debug UI URL. Windows shows an administrator prompt because the script updates the hosts file and forwards port 80 to the configured Ingress NodePort. `LocalHostname` and `KubernetesIngressNodePort` in `infrastructure/local/settings.psd1` control the address and target port.

Other useful actions are `Build` (build local images), `Start` (start existing images), `Stop`, `Restart`, `Publish -ImageRegistry <registry>` (push images to an explicitly selected registry), `Registry` (port-forward MLflow), and `Database` (port-forward PostgreSQL). Run `./scripts/kubernetes.ps1 Status` to inspect the cluster at any time.

The first startup also initializes service database schemas and applies the platform workloads. A ready web console does not imply that a model is ready: inference requires a deployment configured by an administrator and a working model runtime.

## Configuration

`.env.example` is the configuration reference for PostgreSQL container initialization, the shared `DATABASE_URL`, `INTERNAL_AUTH_SECRET`, and `DEBUG` setting, service-specific HTTP hosts and credentials, and external infrastructure credentials. `POSTGRES_DB`, `POSTGRES_USER`, and `POSTGRES_PASSWORD` initialize the PostgreSQL container; all application services use the shared `DATABASE_URL`. Listener ports and fixed internal service addresses are defined by the platform. Infrastructure versions, local hostname, Ingress NodePort, storage sizes, and GPU node settings live in `infrastructure/local/settings.psd1`. The launcher verifies that the cluster publishes a physical GPU resource and the `nvidia` RuntimeClass.

By default, the script builds application images and imports them into the named k3d cluster with `k3d image import`. To publish images, pass `-ImageRegistry <registry>` to `Publish`; then pass the same registry to `Up` or `Start` to deploy them.

## Known limits

- The project does not claim production readiness, high availability, or service-level guarantees.
- Model inference depends on GPU passthrough to the k3d node, the NVIDIA device plugin/runtime, available VRAM, and an administrator-configured ready deployment. There is no launcher fallback to CPU or another engine.
- The NVIDIA device plugin advertises physical GPUs without time-slicing. Each model replica requests the configured GPU count; replicas beyond available GPUs remain Pending until a GPU is available.
- GPU remains unverified until a real Kubernetes GPU Pod executes CUDA work and a model deployment completes inference in k3d. Docker Desktop `docker run --gpus all` alone does not establish this.
- The Docker Desktop Kubernetes cluster is not the target and is not deleted or modified by the k3d lifecycle script.
- The local hostname helper changes Windows networking configuration and requires an elevated shell.
- The example secrets and storage values are for local development. Set your own values before starting the platform.

---

[Back to top](#model-serving-platform)
