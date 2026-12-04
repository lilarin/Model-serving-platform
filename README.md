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
    Serving --> Inference
    Inference -->|enqueue and notify| Redis[(Redis / ARQ)]
    Inference -->|task state, results, stream events| DB[(PostgreSQL)]
    Worker[Inference worker] --> Redis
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

Serving authenticates an application key, resolves the requested deployment, and hands the request into the platform’s task and billing flow. Inference records the task, schedules generation through ARQ on Redis, and stores its state and results in PostgreSQL. A worker calls the model runtime; usage and the final outcome feed the billing ledger. The web console uses the platform APIs for account and administrative workflows.

## Technology

| Area | Main technologies |
| --- | --- |
| Web console | React, TypeScript, Vite |
| Backend services | Python 3.12, FastAPI, Pydantic, Tortoise ORM |
| Data and work queue | PostgreSQL, Redis, ARQ |
| Model operations | Kubernetes, vLLM-compatible runtime, MLflow |
| Local routing and monitoring | Traefik Ingress, Prometheus, Grafana |

## Run locally

The included setup targets **Windows with Docker Desktop Kubernetes**. It uses a local image build/import flow by default and expects a compatible NVIDIA GPU runtime for model inference.

### Requirements

- Windows, Docker Desktop with Kubernetes enabled, and the Docker CLI.
- PowerShell 7 or later and `kubectl` configured for the Docker Desktop cluster.
- An NVIDIA GPU and a working Kubernetes NVIDIA device-plugin/runtime setup for model inference.
- Administrator access for the optional local hostname setup, which edits the Windows hosts file and configures a port proxy.

### Start the platform

From the repository root, create the local environment file:

```powershell
Copy-Item .env.example .env
```

Edit `.env`: replace every `replace-with-...` value with a local secret, then review the hostname, ingress port, image mode, and GPU settings. Keep this file local; it contains credentials.

Build the images and start the Kubernetes workloads:

```powershell
./scripts/kubernetes.ps1 Up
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

Other useful actions are `Build` (build local images), `Start` (start existing images), `Stop`, `Restart`, `Publish` (push images when registry mode is configured), `Registry` (port-forward MLflow), and `Database` (port-forward PostgreSQL). Run `./scripts/kubernetes.ps1 Status` to inspect the cluster at any time.

The first startup also initializes service database schemas and applies the platform workloads. A ready web console does not imply that a model is ready: inference requires a deployment configured by an administrator and a working model runtime.

## Configuration

`.env.example` is the configuration reference. It includes local service endpoints and credentials, image settings, Ingress hostname and NodePort, storage sizes, and GPU runtime settings. The Kubernetes script validates required values before applying workloads.

The default image mode is `local`: the script builds images and imports them into the Docker Desktop Kubernetes node. Registry mode requires a configured registry and image names; use `Publish` to build and push images, then `Up` or `Start` to deploy them.

## Known limits

- The project does not claim production readiness, high availability, or service-level guarantees.
- Model inference depends on local GPU and Kubernetes runtime support, available VRAM, and an administrator-configured ready deployment.
- The sample setup is tailored to Docker Desktop Kubernetes on Windows; other cluster environments may need changes to image delivery, GPU integration, hostname routing, and storage.
- The local hostname helper changes Windows networking configuration and requires an elevated shell.
- The example secrets and storage values are for local development. Set your own values before starting the platform.

## Further reading

- [Platform documentation](docs/)
- [Research-Agent README — structure and presentation reference](https://github.com/lilarin/Research-Agent)
