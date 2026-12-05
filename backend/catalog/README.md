# Local model lifecycle

Run the single Catalog lifecycle CLI from the repository root after configuring `.env` and starting the platform dependencies. It downloads from Hugging Face, publishes to the local MLflow registry, and records the deployment in Catalog.

```powershell
uv run --directory backend/catalog python -m entrypoints.models install `
  --hf-repo Qwen/Qwen2.5-0.5B-Instruct `
  --tenant-id <tenant-uuid> `
  --deployment-name qwen-0-5b
```

`install` resolves the selected Hugging Face revision to a commit SHA, downloads that exact snapshot, publishes it to MLflow, and creates the model, deployment, revision, and disabled runtime record in Catalog. Use `--hf-revision <branch-tag-or-commit>` to choose a revision. The runtime starts disabled; an administrator enables it and sets replicas/GPU memory through the existing validated controls. A Billing rate must be configured before the model is available for paid inference.

List all local Catalog deployments and their source revision/runtime configuration:

```powershell
uv run --directory backend/catalog python -m entrypoints.models list
```

Remove a local deployment by its Catalog name:

```powershell
uv run --directory backend/catalog python -m entrypoints.models remove `
  --deployment-name qwen-0-5b
```

`remove` disables the runtime and waits for `DISABLED` before deleting its Catalog records. It removes an MLflow version only when no remaining Catalog record references it; Hugging Face is never modified. MLflow deletion is soft, so artifact files are physically reclaimed by MLflow garbage collection. Billing is a separate service: its stale rate row may remain after removal, but it is hidden because pricing lists are joined against existing Catalog deployments.
