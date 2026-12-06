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

Serving proxies OpenAI-compatible requests to Inference, including streamed SSE responses. Inference sends each request through RabbitMQ and uses a temporary reply queue for the synchronous result or SSE deltas. The worker calls the model runtime and asks Billing to reserve, settle, or release usage. Billing stores usage metadata and token counts, not prompts or generated output. Inference does not persist tasks, prompts, or results, and does not need Redis. The web console uses the platform APIs for account and administrative workflows.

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
- The local `.env` must set `PLATFORM_KUBERNETES_GPU_ENABLED=true`, a cluster name, its matching `k3d-<name>` context, and explicit K3s/CUDA/Container Toolkit versions.
- Administrator access for the optional local hostname setup, which edits the Windows hosts file and configures a port proxy.

### Start the platform

From the repository root, create the local environment file:

```powershell
Copy-Item .env.example .env
```

Edit `.env`: replace every `replace-with-...` value with a local secret, then review the hostname, ingress port, image mode, cluster name/context, `PLATFORM_K3D_VERSION`, and GPU node image/version settings. Keep this file local; it contains credentials.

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

The script prints the local HTTP address after it updates the hosts file and forwards port 80 to the configured Kubernetes Ingress NodePort. If you skip this step, use the configured hostname with the ingress NodePort from `.env`.

When all five service `*_DEBUG` settings are `true`, `scripts/kubernetes.ps1 Start` configures the local hostname and prints the portless debug UI URL. Windows shows an administrator prompt because the script updates the hosts file and forwards port 80 to the configured Ingress NodePort. `PLATFORM_LOCAL_HOSTNAME` and `PLATFORM_KUBERNETES_INGRESS_NODE_PORT` in `.env` control the address and target port.

Other useful actions are `Build` (build local images), `Start` (start existing images), `Stop`, `Restart`, `Publish` (push images when registry mode is configured), `Registry` (port-forward MLflow), and `Database` (port-forward PostgreSQL). Run `./scripts/kubernetes.ps1 Status` to inspect the cluster at any time.

The first startup also initializes service database schemas and applies the platform workloads. A ready web console does not imply that a model is ready: inference requires a deployment configured by an administrator and a working model runtime.

## Configuration

`.env.example` is the configuration reference for secrets, database connection strings, HTTP host/port/debug/CORS overrides, and local deployment settings. Fixed internal service addresses, along with ordinary application limits and timeouts, live in each service's `Settings`. Infrastructure image versions, Ingress hostname/NodePort, storage sizes, and k3d/GPU node settings remain external because the launcher and Kubernetes manifests consume them. The launcher rejects a missing or disabled GPU setting, a context that differs from `k3d-<cluster-name>`, and a cluster that does not publish the configured GPU resource and `nvidia` RuntimeClass.

The default image mode is `local`: the script builds application images and imports them into the named k3d cluster with `k3d image import`. Registry mode requires a configured registry and image names; use `Publish` to build and push images, then `Up` or `Start` to deploy them.

## Known limits

- The project does not claim production readiness, high availability, or service-level guarantees.
- Model inference depends on GPU passthrough to the k3d node, the NVIDIA device plugin/runtime, available VRAM, and an administrator-configured ready deployment. There is no launcher fallback to CPU or another engine.
- GPU remains unverified until a real Kubernetes GPU Pod executes CUDA work and a model deployment completes inference in k3d. Docker Desktop `docker run --gpus all` alone does not establish this.
- The Docker Desktop Kubernetes cluster is not the target and is not deleted or modified by the k3d lifecycle script.
- The local hostname helper changes Windows networking configuration and requires an elevated shell.
- The example secrets and storage values are for local development. Set your own values before starting the platform.

---

[Back to top](#model-serving-platform)
