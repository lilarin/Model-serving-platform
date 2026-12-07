from collections.abc import AsyncGenerator
from contextlib import AsyncExitStack, asynccontextmanager
from dataclasses import dataclass

import httpx
from tortoise.contrib.fastapi import RegisterTortoise

from app.config import Settings
from app.database import database_config
from src.dataclasses.kubernetes_runtime import KubernetesRuntimeSettings
from src.integrations.identity import IdentityClient
from src.integrations.kubernetes_runtime import KubernetesModelRuntime
from src.integrations.mlflow_registry import MLflowCredentials, MLflowRegistry
from src.integrations.runtime_tokenizer import HttpRuntimeTokenizer
from src.repositories.runtime import PostgresRuntimeRepository
from src.repositories.runtime_unit_of_work import PostgresModelRuntimeUnitOfWork
from src.services.model_runtime import ModelRuntimeController


@dataclass(frozen=True)
class CatalogRuntime:
    settings: Settings
    model_runtime_controller: ModelRuntimeController
    identity_client: IdentityClient


@asynccontextmanager
async def open_runtime(
    settings: Settings,
    *,
    ensure_mlflow_reader: bool = True,
) -> AsyncGenerator[CatalogRuntime, None]:
    async with AsyncExitStack() as stack:
        await stack.enter_async_context(
            RegisterTortoise(config=database_config(settings.database_url))
        )
        model_runtime_settings = KubernetesRuntimeSettings(
            kubernetes_runtime_namespace=settings.kubernetes_runtime_namespace,
            kubernetes_cluster_domain=settings.kubernetes_cluster_domain,
            model_runtime_port=settings.model_runtime_port,
            gpu_memory_refresh_seconds=settings.gpu_memory_refresh_seconds,
            kubernetes_gpu_resource_name=settings.kubernetes_gpu_resource_name,
            kubernetes_gpu_runtime_class=settings.kubernetes_gpu_runtime_class,
            vllm_image=settings.vllm_image,
            mlflow_image=settings.mlflow_image,
            mlflow_tracking_uri=settings.mlflow_tracking_uri,
            mlflow_runtime_secret_name=settings.mlflow_runtime_secret_name,
            model_start_timeout_seconds=settings.model_start_timeout_seconds,
            poll_interval_seconds=settings.poll_interval_seconds,
            vllm_max_model_len=settings.vllm_max_model_len,
            vllm_max_num_seqs=settings.vllm_max_num_seqs,
            vllm_swap_space_gib=settings.vllm_swap_space_gib,
            model_runtime_cpu_request=settings.model_runtime_cpu_request,
            model_runtime_memory_request=settings.model_runtime_memory_request,
            model_runtime_cpu_limit=settings.model_runtime_cpu_limit,
            model_runtime_memory_limit=settings.model_runtime_memory_limit,
            model_download_cpu_request=settings.model_download_cpu_request,
            model_download_cpu_limit=settings.model_download_cpu_limit,
            model_download_memory_request=settings.model_download_memory_request,
            model_download_memory_limit=settings.model_download_memory_limit,
            model_runtime_termination_grace_seconds=settings.model_runtime_termination_grace_seconds,
            kubernetes_gpu_driver_library_path=settings.kubernetes_gpu_driver_library_path,
            model_runtime_replicas=settings.model_runtime_replicas,
            model_runtime_max_surge=settings.model_runtime_max_surge,
            model_runtime_gpu_memory_gib=settings.model_runtime_gpu_memory_gib,
        )
        model_runtime = KubernetesModelRuntime.in_cluster(model_runtime_settings)
        stack.push_async_callback(model_runtime.close)
        runtime_http = await stack.enter_async_context(
            httpx.AsyncClient(timeout=settings.request_timeout_seconds)
        )
        mlflow_registry = MLflowRegistry(
            MLflowCredentials(
                tracking_uri=settings.mlflow_tracking_uri,
                publish_tracking_uri=settings.mlflow_publish_tracking_uri,
                admin_username=settings.mlflow_admin_username,
                admin_password=settings.mlflow_admin_password.get_secret_value(),
                runtime_username=settings.mlflow_runtime_username,
                runtime_password=settings.mlflow_runtime_password.get_secret_value(),
            )
        )
        if ensure_mlflow_reader:
            await mlflow_registry.ensure_runtime_reader(runtime_http)
        identity_client = IdentityClient(
            runtime_http,
            settings.identity_service_url,
            settings.internal_secret.get_secret_value(),
        )
        controller = ModelRuntimeController(
            PostgresRuntimeRepository(),
            PostgresModelRuntimeUnitOfWork(),
            model_runtime,
            settings.model_start_timeout_seconds,
            settings.poll_interval_seconds,
            settings.model_runtime_replicas,
            settings.model_runtime_max_surge,
            settings.model_runtime_gpu_memory_gib,
            HttpRuntimeTokenizer(runtime_http),
        )
        yield CatalogRuntime(settings, controller, identity_client)
