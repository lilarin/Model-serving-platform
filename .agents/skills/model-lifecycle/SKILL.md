---
name: model-lifecycle
description: Install, inspect, and remove models in this repository using its single model lifecycle CLI.
---

# Model lifecycle

Use the Catalog lifecycle CLI for every local model install, listing, or removal. Never download Hugging Face files manually, edit Catalog records directly, clean MLflow manually, or change Kubernetes resources as part of model lifecycle work.

Run commands from the repository root after configuring `.env` and starting the platform dependencies:

`.env.example` documents shared application credentials, database connection,
and `DEBUG`. Local cluster, image, and GPU settings are in
`infrastructure/local/settings.psd1`; the launcher reads that file, but the
model lifecycle CLI does not. When running the CLI directly, its required
Catalog runtime settings must also be available in the process environment.

```powershell
uv run --directory backend/catalog python -m entrypoints.models install --hf-repo <owner/repository> --tenant-id <tenant-uuid> --deployment-name <name>
uv run --directory backend/catalog python -m entrypoints.models list
uv run --directory backend/catalog python -m entrypoints.models remove --deployment-name <name>
```

`install` resolves and pins a Hugging Face revision, downloads it, publishes it to the local MLflow registry, and creates Catalog model/deployment/runtime records. The runtime remains disabled. An administrator must enable it and set replicas/GPU memory using the platform's validated runtime controls; a Billing rate is also needed for paid inference.

`list` reports Catalog deployments, their Hugging Face source/revision, and runtime status/resources.

`remove` disables the runtime, waits until it is stopped, then removes the local Catalog records and unshared MLflow version. It never changes the Hugging Face repository. MLflow deletion is soft; its garbage collector reclaims artifact files. Billing is separately owned: an old rate row can remain, but it is not shown once its Catalog deployment is gone.
