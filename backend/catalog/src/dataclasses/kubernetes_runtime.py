from dataclasses import dataclass
from decimal import Decimal


@dataclass(frozen=True, slots=True)
class KubernetesRuntimeSettings:
    kubernetes_runtime_namespace: str
    kubernetes_cluster_domain: str
    model_runtime_port: int
    gpu_memory_refresh_seconds: float
    kubernetes_gpu_resource_name: str
    kubernetes_gpu_count: int
    kubernetes_gpu_runtime_class: str
    vllm_image: str
    mlflow_image: str
    mlflow_tracking_uri: str
    mlflow_runtime_secret_name: str
    model_start_timeout_seconds: float
    poll_interval_seconds: float
    vllm_max_model_len: int
    vllm_max_num_seqs: int
    vllm_swap_space_gib: Decimal
    model_runtime_cpu_request: str
    model_runtime_memory_request: str
    model_runtime_cpu_limit: str
    model_runtime_memory_limit: str
    model_download_cpu_request: str
    model_download_cpu_limit: str
    model_download_memory_request: str
    model_download_memory_limit: str
    model_runtime_termination_grace_seconds: int
    kubernetes_gpu_driver_library_path: str
    model_runtime_replicas: int
    model_runtime_max_surge: int
    model_runtime_gpu_memory_gib: Decimal
