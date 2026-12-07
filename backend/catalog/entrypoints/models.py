import argparse
import asyncio
import json
import tempfile
from dataclasses import asdict
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
from uuid import UUID, uuid4

from tortoise import Tortoise

from app.config import get_settings
from app.database import database_config, publish_database_url
from src.integrations.huggingface import download_snapshot, resolve_revision
from src.integrations.kubernetes_runtime import runtime_resource_names
from src.integrations.mlflow_registry import MLflowCredentials, MLflowRegistry
from src.repositories.runtime import PostgresRuntimeRepository
from src.repositories.unit_of_work import (
    PostgresModelLifecycleUnitOfWork,
    PostgresModelPublicationUnitOfWork,
)
from src.schemas.model_lifecycle import ModelRemovalRequest
from src.schemas.model_publication import (
    CatalogDeploymentRequest,
    ModelPublicationRequest,
)
from src.services.model_lifecycle import ModelLifecycleService
from src.services.model_publication import ModelPublicationService


def _registry(settings) -> MLflowRegistry:
    return MLflowRegistry(
        MLflowCredentials(
            tracking_uri=settings.mlflow_tracking_uri,
            publish_tracking_uri=settings.mlflow_publish_tracking_uri,
            admin_username=settings.mlflow_admin_username,
            admin_password=settings.mlflow_admin_password.get_secret_value(),
            runtime_username=settings.mlflow_runtime_username,
            runtime_password=settings.mlflow_runtime_password.get_secret_value(),
        )
    )


def _install_parser(subparsers: argparse._SubParsersAction) -> None:
    parser = subparsers.add_parser(
        "install",
        help="publish a pinned HF model and create its Catalog deployment",
    )
    parser.add_argument("--hf-repo", required=True)
    parser.add_argument(
        "--hf-revision",
        help="HF branch, tag, or commit; omitted to use the repository default",
    )
    parser.add_argument("--deployment-name", required=True)
    parser.add_argument("--tenant-id", type=UUID, required=True)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Install, list, or remove local Hugging Face model deployments."
    )
    subparsers = parser.add_subparsers(dest="command", required=True)
    _install_parser(subparsers)
    subparsers.add_parser("list", help="list locally registered model deployments")
    remove = subparsers.add_parser(
        "remove",
        help="disable and remove one local deployment and its unshared MLflow version",
    )
    remove.add_argument("--deployment-name", required=True)
    return parser.parse_args()


def _deployment_request(args, settings, deployment_id, revision_id):
    runtime_name, service_name, endpoint = runtime_resource_names(
        revision_id,
        settings.kubernetes_runtime_namespace,
        settings.kubernetes_cluster_domain,
        settings.model_runtime_port,
    )
    return CatalogDeploymentRequest(
        deployment_id=deployment_id,
        deployment_revision_id=revision_id,
        deployment_name=args.deployment_name,
        is_public=True,
        max_input_characters=settings.model_max_input_characters,
        max_output_tokens=settings.vllm_max_model_len,
        max_temperature=settings.model_max_temperature,
        capabilities={
            "temperature": True,
            "streaming": True,
            "reasoning_effort": False,
            "tools": False,
            "structured_output": False,
            "multimodal": False,
        },
        adapter_support="none",
        concurrency_limit=settings.vllm_max_num_seqs,
        runtime_name=runtime_name,
        service_name=service_name,
        runtime_endpoint=endpoint,
        runtime_replicas=settings.model_runtime_replicas,
        runtime_gpu_memory_bytes=int(
            (settings.model_runtime_gpu_memory_gib * Decimal(1024**3)).to_integral_value(
                rounding=ROUND_HALF_UP
            )
        ),
    )


async def install(args: argparse.Namespace) -> None:
    settings = get_settings()
    commit_sha = resolve_revision(args.hf_repo, args.hf_revision)
    database_url = publish_database_url(
        settings.database_url, settings.database_publish_port
    )
    await Tortoise.init(config=database_config(database_url))
    try:
        model_id = uuid4()
        deployment_id = uuid4()
        revision_id = uuid4()
        model_identifier = f"{args.hf_repo}@{commit_sha}"
        with tempfile.TemporaryDirectory(prefix="catalog-hf-") as directory:
            source_directory = download_snapshot(
                args.hf_repo,
                commit_sha,
                Path(directory),
            )
            request = ModelPublicationRequest(
                source_directory=source_directory,
                model_id=model_id,
                tenant_id=args.tenant_id,
                model_name=args.hf_repo,
                model_identifier=model_identifier,
                registry_name=f"model-{model_id.hex}",
            )
            version = await ModelPublicationService(
                _registry(settings), PostgresModelPublicationUnitOfWork()
            ).publish_with_deployment(
                request,
                _deployment_request(args, settings, deployment_id, revision_id),
            )
            print(json.dumps(version.model_dump(mode="json"), indent=2))
            print(
                f"Created deployment '{args.deployment_name}' ({deployment_id}) "
                "in DISABLED state. An administrator must enable it and set its "
                "replica/GPU resources through the validated runtime controls. "
                "Set a Billing rate before it appears in the serving model list."
            )
    finally:
        await Tortoise.close_connections()


async def remove(args: argparse.Namespace) -> None:
    settings = get_settings()
    database_url = publish_database_url(
        settings.database_url, settings.database_publish_port
    )
    await Tortoise.init(config=database_config(database_url))
    try:
        registry = _registry(settings)
        await ModelLifecycleService(
            PostgresModelLifecycleUnitOfWork(),
            PostgresRuntimeRepository(),
            registry,
            settings.model_start_timeout_seconds,
            settings.poll_interval_seconds,
        ).remove(
            ModelRemovalRequest(
                deployment_name=args.deployment_name,
            )
        )
        print(
            f"Removed local deployment '{args.deployment_name}'; "
            "unshared Catalog and MLflow records were removed; Hugging Face was not changed."
        )
    finally:
        await Tortoise.close_connections()


async def list_models() -> None:
    settings = get_settings()
    database_url = publish_database_url(
        settings.database_url, settings.database_publish_port
    )
    await Tortoise.init(config=database_config(database_url))
    try:
        async with PostgresModelLifecycleUnitOfWork().transaction() as repository:
            models = await repository.list_deployments()
        print(json.dumps([asdict(model) for model in models], indent=2, default=str))
    finally:
        await Tortoise.close_connections()


def main() -> None:
    args = parse_args()
    if args.command == "install":
        operation = install(args)
    elif args.command == "list":
        operation = list_models()
    else:
        operation = remove(args)
    asyncio.run(operation)


if __name__ == "__main__":
    main()
