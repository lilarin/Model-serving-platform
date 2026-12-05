from decimal import Decimal
from functools import lru_cache
from pathlib import Path

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=PROJECT_ROOT / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
        populate_by_name=True,
    )

    database_url: str = Field(alias="PLATFORM_CATALOG_DATABASE_URL")
    database_publish_port: int = Field(
        default=5432,
        alias="PLATFORM_CATALOG_PUBLISH_DATABASE_PORT",
        gt=0,
        le=65535,
    )
    internal_secret: SecretStr = Field(alias="PLATFORM_CATALOG_INTERNAL_SECRET")
    host: str = Field(default="0.0.0.0", alias="PLATFORM_CATALOG_HOST")
    port: int = Field(default=8000, alias="PLATFORM_CATALOG_PORT", gt=0, le=65535)
    debug: bool = Field(default=False, alias="PLATFORM_CATALOG_DEBUG")
    max_page_size: int = Field(default=100, gt=0)
    cors_origins: list[str] = Field(
        default_factory=list, alias="PLATFORM_CATALOG_CORS_ORIGINS"
    )
    identity_service_url: str = "http://identity:8000"
    mlflow_tracking_uri: str = Field(alias="PLATFORM_CATALOG_MLFLOW_TRACKING_URI")
    mlflow_admin_username: str = Field(alias="PLATFORM_MLFLOW_ADMIN_USERNAME")
    mlflow_admin_password: SecretStr = Field(alias="PLATFORM_MLFLOW_ADMIN_PASSWORD")
    mlflow_runtime_username: str = Field(alias="PLATFORM_MLFLOW_RUNTIME_USERNAME")
    mlflow_runtime_password: SecretStr = Field(alias="PLATFORM_MLFLOW_RUNTIME_PASSWORD")
    mlflow_image: str = Field(alias="PLATFORM_MLFLOW_IMAGE")
    mlflow_runtime_secret_name: str = Field(
        default="mlflow-runtime-credentials",
        alias="PLATFORM_CATALOG_MLFLOW_RUNTIME_SECRET_NAME",
    )
    mlflow_publish_tracking_uri: str = Field(
        alias="PLATFORM_CATALOG_MLFLOW_PUBLISH_TRACKING_URI"
    )
    kubernetes_runtime_namespace: str = Field(
        alias="PLATFORM_CATALOG_KUBERNETES_RUNTIME_NAMESPACE", min_length=1
    )
    kubernetes_cluster_domain: str = "cluster.local"
    model_runtime_port: int = Field(default=8000, gt=0, le=65535)
    gpu_memory_refresh_seconds: float = Field(default=5, gt=0)
    kubernetes_gpu_resource_name: str = Field(
        default="nvidia.com/gpu",
        alias="PLATFORM_CATALOG_KUBERNETES_GPU_RESOURCE_NAME",
    )
    kubernetes_gpu_count: int = Field(default=1, gt=0)
    kubernetes_gpu_runtime_class: str = Field(
        default="nvidia",
        alias="PLATFORM_CATALOG_KUBERNETES_GPU_RUNTIME_CLASS",
    )
    vllm_image: str = Field(alias="PLATFORM_CATALOG_VLLM_IMAGE", min_length=1)
    model_start_timeout_seconds: float = Field(default=300, gt=0)
    poll_interval_seconds: float = Field(default=5, gt=0)
    vllm_max_model_len: int = Field(default=2048, gt=0)
    model_max_input_characters: int = Field(default=8192, gt=0)
    model_max_temperature: float = Field(default=2.0, ge=0)
    vllm_max_num_seqs: int = Field(default=1, gt=0)
    vllm_swap_space_gib: Decimal = Field(default=Decimal(0), ge=0)
    model_runtime_cpu_request: str = "500m"
    model_runtime_memory_request: str = "2Gi"
    model_runtime_cpu_limit: str = "4"
    model_runtime_memory_limit: str = "6Gi"
    model_download_cpu_request: str = "250m"
    model_download_cpu_limit: str = "1"
    model_download_memory_request: str = "512Mi"
    model_download_memory_limit: str = "2Gi"
    model_runtime_termination_grace_seconds: int = Field(default=60, gt=0)
    kubernetes_gpu_driver_library_path: str = Field(
        default="",
        alias="PLATFORM_CATALOG_KUBERNETES_GPU_DRIVER_LIBRARY_PATH",
    )
    model_runtime_replicas: int = Field(default=1, gt=0)
    model_runtime_max_surge: int = Field(default=1, gt=0)
    model_runtime_gpu_memory_gib: Decimal = Field(default=Decimal(1), gt=0)
    request_timeout_seconds: float = Field(default=30, gt=0)


@lru_cache
def get_settings() -> Settings:
    return Settings()  # pyright: ignore[reportCallIssue]
