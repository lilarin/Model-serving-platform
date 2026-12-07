from __future__ import annotations

import asyncio
from typing import cast
from uuid import UUID, uuid4

from fastapi import status
from kubernetes.aio import client, config
from kubernetes.aio.client import Configuration
from kubernetes.aio.client.exceptions import ApiException
from kubernetes.aio.stream import WsApiClient

from src.dataclasses.kubernetes_runtime import KubernetesRuntimeSettings
from src.dataclasses.model_runtime import GpuMemory, ModelRuntimeInstance
from src.dataclasses.runtime import RuntimeDeploymentStatus
from src.schemas.catalog import ModelRuntimeSpec

RUNTIME_LABEL = "app"
RUNTIME_LABEL_VALUE = "platform-model-runtime"
REVISION_LABEL = "platform.io/model-revision"


class KubernetesModelRuntime:
    def __init__(
        self,
        apps: client.AppsV1Api,
        core: client.CoreV1Api,
        api_client: client.ApiClient,
        settings: KubernetesRuntimeSettings,
    ) -> None:
        self._apps = apps
        self._core = core
        self._api_client = api_client
        self._settings = settings
        self._namespace = settings.kubernetes_runtime_namespace
        self._gpu_memory_lock = asyncio.Lock()
        self._gpu_memory_cache: tuple[float, GpuMemory] | None = None
        self._gpu_memory_refresh_task: asyncio.Task[None] | None = None
        self._gpu_memory_refresh_attempted_at: float | None = None
        self._gpu_memory_error: str | None = None

    @property
    def api_error_types(self) -> tuple[type[BaseException], ...]:
        return cast(tuple[type[BaseException], ...], (ApiException,))

    @classmethod
    def in_cluster(cls, settings: KubernetesRuntimeSettings) -> KubernetesModelRuntime:
        config.load_incluster_config()  # pyright: ignore[reportUnknownMemberType]
        api_client = client.ApiClient()
        return cls(
            client.AppsV1Api(api_client),
            client.CoreV1Api(api_client),
            api_client,
            settings,
        )

    def resource_names(self, revision_id: UUID) -> tuple[str, str, str]:
        return runtime_resource_names(
            revision_id,
            self._namespace,
            self._settings.kubernetes_cluster_domain,
            self._settings.model_runtime_port,
        )

    async def gpu_memory(self) -> GpuMemory:
        async with self._gpu_memory_lock:
            now = asyncio.get_running_loop().time()
            if (
                self._gpu_memory_cache is not None
                and now - self._gpu_memory_cache[0]
                < self._settings.gpu_memory_refresh_seconds
            ):
                return self._gpu_memory_cache[1]
            memory = await self._discover_gpu_memory()
            self._gpu_memory_error = None
            return memory

    def gpu_memory_snapshot(
        self,
    ) -> tuple[GpuMemory | None, str | None, bool]:
        now = asyncio.get_running_loop().time()
        cache = self._gpu_memory_cache
        if cache is None or now - cache[0] >= self._settings.gpu_memory_refresh_seconds:
            task = self._gpu_memory_refresh_task
            retry_due = (
                self._gpu_memory_refresh_attempted_at is None
                or now - self._gpu_memory_refresh_attempted_at
                >= self._settings.gpu_memory_refresh_seconds
            )
            if (task is None or task.done()) and retry_due:
                self._gpu_memory_refresh_attempted_at = now
                self._gpu_memory_refresh_task = asyncio.create_task(
                    self._refresh_gpu_memory()
                )
        task = self._gpu_memory_refresh_task
        return (
            cache[1] if cache is not None else None,
            self._gpu_memory_error,
            task is not None and not task.done(),
        )

    async def _refresh_gpu_memory(self) -> None:
        try:
            await self.gpu_memory()
        except Exception as error:
            self._gpu_memory_error = f"{type(error).__name__}: {error}"
        else:
            self._gpu_memory_error = None

    async def _discover_gpu_memory(self) -> GpuMemory:
        pods = await self._core.list_namespaced_pod(
            self._namespace,
            label_selector=f"{RUNTIME_LABEL}={RUNTIME_LABEL_VALUE}",
        )
        running = next(
            (
                pod
                for pod in pods.items
                if pod.status is not None and pod.status.phase == "Running"
            ),
            None,
        )
        if (
            running is not None
            and running.metadata is not None
            and running.metadata.name
        ):
            output = await self._exec_nvidia_smi(running.metadata.name)
        else:
            output = await self._probe_nvidia_smi()
        rows = [line.split(",") for line in output.strip().splitlines() if line.strip()]
        if len(rows) != 1 or len(rows[0]) != 2:
            raise RuntimeError("GPU telemetry must report exactly one GPU")
        total_mib, free_mib = (int(value.strip()) for value in rows[0])
        memory = GpuMemory(
            total_bytes=total_mib * 1024**2,
            free_bytes=free_mib * 1024**2,
        )
        self._gpu_memory_cache = (
            asyncio.get_running_loop().time(),
            memory,
        )
        return memory

    async def _exec_nvidia_smi(self, pod_name: str) -> str:
        websocket_client = WsApiClient(
            configuration=cast(
                Configuration,
                self._api_client.configuration,  # pyright: ignore[reportUnknownMemberType]
            )
        )
        core = client.CoreV1Api(websocket_client)
        try:
            output = await core.connect_get_namespaced_pod_exec(
                pod_name,
                self._namespace,
                command=[
                    "nvidia-smi",
                    "--query-gpu=memory.total,memory.free",
                    "--format=csv,noheader,nounits",
                ],
                container="vllm",
                stderr=True,
                stdout=True,
                tty=False,
            )
            return output
        finally:
            await websocket_client.close()

    async def _probe_nvidia_smi(self) -> str:
        name = f"gpu-memory-probe-{uuid4().hex[:8]}"
        driver_mounts, driver_volumes = self._gpu_driver_library()
        pod = client.V1Pod(
            metadata=client.V1ObjectMeta(name=name),
            spec=client.V1PodSpec(
                restart_policy="Never",
                runtime_class_name=self._settings.kubernetes_gpu_runtime_class,
                containers=[
                    client.V1Container(
                        name="probe",
                        image=self._settings.vllm_image,
                        image_pull_policy="IfNotPresent",
                        command=[
                            "nvidia-smi",
                            "--query-gpu=memory.total,memory.free",
                            "--format=csv,noheader,nounits",
                        ],
                        volume_mounts=driver_mounts,
                    )
                ],
                volumes=driver_volumes,
            ),
        )
        await self._core.create_namespaced_pod(self._namespace, pod)
        try:
            async with asyncio.timeout(self._settings.model_start_timeout_seconds):
                while True:
                    current = await self._core.read_namespaced_pod(
                        name, self._namespace
                    )
                    phase = current.status.phase if current.status is not None else ""
                    if phase == "Succeeded":
                        return await self._core.read_namespaced_pod_log(
                            name, self._namespace, container="probe"
                        )
                    if phase == "Failed":
                        output = await self._core.read_namespaced_pod_log(
                            name, self._namespace, container="probe"
                        )
                        raise RuntimeError(
                            f"Kubernetes GPU memory probe failed: {output.strip()}"
                        )
                    await asyncio.sleep(self._settings.poll_interval_seconds)
        finally:
            await self._core.delete_namespaced_pod(
                name, self._namespace, grace_period_seconds=0
            )

    async def ensure(
        self, spec: ModelRuntimeSpec, instance: ModelRuntimeInstance
    ) -> None:
        service = client.V1Service(
            metadata=client.V1ObjectMeta(
                name=instance.service_name,
                namespace=self._namespace,
                labels=self._labels(spec.deployment_revision_id),
            ),
            spec=client.V1ServiceSpec(
                selector=self._labels(spec.deployment_revision_id),
                ports=[
                    client.V1ServicePort(
                        name="http",
                        port=self._settings.model_runtime_port,
                        target_port=self._settings.model_runtime_port,
                    )
                ],
            ),
        )
        await self._create_or_patch_service(service, instance.service_name)

        deployment = self._deployment(spec, instance)
        await self._create_or_patch_deployment(deployment, instance.runtime_name)

    async def _create_or_patch_service(
        self, service: client.V1Service, name: str
    ) -> None:
        try:
            await self._core.read_namespaced_service(name, self._namespace)
        except ApiException as error:
            if error.status != status.HTTP_404_NOT_FOUND:  # pyright: ignore[reportUnknownMemberType]
                raise
            try:
                await self._core.create_namespaced_service(self._namespace, service)
                return
            except ApiException as create_error:
                if create_error.status != status.HTTP_409_CONFLICT:  # pyright: ignore[reportUnknownMemberType]
                    raise
        await self._core.patch_namespaced_service(
            name,
            self._namespace,
            service,
            field_manager="platform-model-controller",
            _content_type="application/strategic-merge-patch+json",
        )

    async def _create_or_patch_deployment(
        self, deployment: client.V1Deployment, name: str
    ) -> None:
        existing = False
        try:
            await self._apps.read_namespaced_deployment(name, self._namespace)
        except ApiException as error:
            if error.status != status.HTTP_404_NOT_FOUND:  # pyright: ignore[reportUnknownMemberType]
                raise
            try:
                await self._apps.create_namespaced_deployment(
                    self._namespace, deployment
                )
                return
            except ApiException as create_error:
                if create_error.status != status.HTTP_409_CONFLICT:  # pyright: ignore[reportUnknownMemberType]
                    raise
                existing = True
        else:
            existing = True
        deployment_body = self._api_client.sanitize_for_serialization(deployment)
        if existing:
            pod_spec = deployment_body["spec"]["template"]["spec"]
            containers = [
                *pod_spec["containers"],
                *pod_spec.get("initContainers", []),
            ]
            for container in containers:
                resources = container["resources"]
                for resource_type in ("requests", "limits"):
                    resources.setdefault(resource_type, {})[
                        self._settings.kubernetes_gpu_resource_name
                    ] = None
        await self._apps.patch_namespaced_deployment(
            name,
            self._namespace,
            deployment_body,
            field_manager="platform-model-controller",
            _content_type="application/strategic-merge-patch+json",
        )

    async def deployment(self, name: str) -> client.V1Deployment:
        return await self._apps.read_namespaced_deployment(name, self._namespace)

    async def deployment_status(
        self, name: str, replicas: int
    ) -> RuntimeDeploymentStatus:
        deployment = await self.deployment(name)
        return RuntimeDeploymentStatus(
            ready=self.deployment_ready(deployment, replicas),
            serving=self.deployment_serving(deployment),
            failure=self.deployment_failure(deployment),
            ready_replicas=deployment.status.ready_replicas or 0
            if deployment.status is not None
            else 0,
            available_replicas=deployment.status.available_replicas or 0
            if deployment.status is not None
            else 0,
        )

    @staticmethod
    def is_not_found(error: BaseException) -> bool:
        return (
            isinstance(error, ApiException)
            and error.status == status.HTTP_404_NOT_FOUND
        )  # pyright: ignore[reportUnknownMemberType, reportUnknownVariableType]

    async def scale_to_zero(self, name: str) -> None:
        await self._apps.patch_namespaced_deployment_scale(
            name,
            self._namespace,
            client.V1Scale(
                spec=client.V1ScaleSpec(replicas=0),
                metadata=client.V1ObjectMeta(name=name),
            ),
        )

    async def wait_scaled_down(self, name: str) -> None:
        async with asyncio.timeout(self._settings.model_start_timeout_seconds):
            while True:
                deployment = await self.deployment(name)
                status = deployment.status
                if status is None or (
                    not status.replicas and not status.ready_replicas
                ):
                    return
                await asyncio.sleep(self._settings.poll_interval_seconds)

    async def wait_available(
        self, instance: ModelRuntimeInstance
    ) -> client.V1Deployment:
        async with asyncio.timeout(self._settings.model_start_timeout_seconds):
            while True:
                deployment = await self.deployment(instance.runtime_name)
                if self.deployment_ready(deployment, instance.replicas):
                    return deployment
                failure = self.deployment_failure(deployment)
                if failure is not None:
                    raise RuntimeError(failure)
                await asyncio.sleep(self._settings.poll_interval_seconds)

    def _deployment(
        self, spec: ModelRuntimeSpec, instance: ModelRuntimeInstance
    ) -> client.V1Deployment:
        labels = self._labels(spec.deployment_revision_id)
        arguments = [
            "/model",
            "--served-model-name",
            spec.model_identifier,
            "--dtype",
            "float16",
            "--max-model-len",
            str(self._settings.vllm_max_model_len),
            "--max-num-seqs",
            str(self._settings.vllm_max_num_seqs),
            "--swap-space",
            str(self._settings.vllm_swap_space_gib),
            "--gpu-memory-utilization",
            str(instance.gpu_memory_utilization),
            "--port",
            str(self._settings.model_runtime_port),
            "--enforce-eager",
        ]
        resources = client.V1ResourceRequirements(
            requests={
                "cpu": self._settings.model_runtime_cpu_request,
                "memory": self._settings.model_runtime_memory_request,
            },
            limits={
                "cpu": self._settings.model_runtime_cpu_limit,
                "memory": self._settings.model_runtime_memory_limit,
            },
        )
        volume_mounts = [
            client.V1VolumeMount(name="model-artifact", mount_path="/model"),
        ]
        volumes = [
            client.V1Volume(
                name="model-artifact",
                empty_dir=client.V1EmptyDirVolumeSource(),
            ),
        ]
        driver_mounts, driver_volumes = self._gpu_driver_library()
        volume_mounts.extend(driver_mounts)
        volumes.extend(driver_volumes)
        container = client.V1Container(
            name="vllm",
            image=self._settings.vllm_image,
            image_pull_policy="IfNotPresent",
            command=["vllm", "serve"],
            args=arguments,
            ports=[
                client.V1ContainerPort(container_port=self._settings.model_runtime_port)
            ],
            startup_probe=client.V1Probe(
                http_get=client.V1HTTPGetAction(
                    path="/v1/models", port=self._settings.model_runtime_port
                ),
                period_seconds=10,
                failure_threshold=90,
            ),
            readiness_probe=client.V1Probe(
                http_get=client.V1HTTPGetAction(
                    path="/v1/models", port=self._settings.model_runtime_port
                ),
                period_seconds=5,
            ),
            resources=resources,
            volume_mounts=volume_mounts,
            lifecycle=client.V1Lifecycle(
                pre_stop=client.V1LifecycleHandler(
                    _exec=client.V1ExecAction(
                        command=[
                            "python",
                            "-c",
                            self._drain_requests_script(),
                        ]
                    )
                )
            ),
        )
        download_container = client.V1Container(
            name="download-model-artifact",
            image=self._settings.mlflow_image,
            image_pull_policy="IfNotPresent",
            command=[
                "python",
                "-c",
                "import os; from mlflow.artifacts import download_artifacts; "
                "download_artifacts(artifact_uri=os.environ['MLFLOW_MODEL_URI'], "
                "dst_path=os.environ['MODEL_DIR'])",
            ],
            env=[
                client.V1EnvVar(
                    name="MLFLOW_TRACKING_URI",
                    value=self._settings.mlflow_tracking_uri,
                ),
                client.V1EnvVar(name="MLFLOW_MODEL_URI", value=spec.source_uri),
                client.V1EnvVar(name="MODEL_DIR", value="/model"),
                client.V1EnvVar(
                    name="MLFLOW_TRACKING_USERNAME",
                    value_from=client.V1EnvVarSource(
                        secret_key_ref=client.V1SecretKeySelector(
                            name=self._settings.mlflow_runtime_secret_name,
                            key="MLFLOW_TRACKING_USERNAME",
                        )
                    ),
                ),
                client.V1EnvVar(
                    name="MLFLOW_TRACKING_PASSWORD",
                    value_from=client.V1EnvVarSource(
                        secret_key_ref=client.V1SecretKeySelector(
                            name=self._settings.mlflow_runtime_secret_name,
                            key="MLFLOW_TRACKING_PASSWORD",
                        )
                    ),
                ),
            ],
            resources=client.V1ResourceRequirements(
                requests={
                    "cpu": self._settings.model_download_cpu_request,
                    "memory": self._settings.model_download_memory_request,
                },
                limits={
                    "cpu": self._settings.model_download_cpu_limit,
                    "memory": self._settings.model_download_memory_limit,
                },
            ),
            volume_mounts=[
                client.V1VolumeMount(name="model-artifact", mount_path="/model")
            ],
        )
        pod_spec = client.V1PodSpec(
            containers=[container],
            init_containers=[download_container],
            runtime_class_name=self._settings.kubernetes_gpu_runtime_class,
            volumes=volumes,
            termination_grace_period_seconds=(
                self._settings.model_runtime_termination_grace_seconds
            ),
        )
        model_name, separator, model_revision = spec.model_identifier.rpartition("@")
        if not separator:
            model_name = spec.model_identifier
            model_revision = "unknown"
        template = client.V1PodTemplateSpec(
            metadata=client.V1ObjectMeta(
                labels=labels,
                annotations={
                    "platform.io/model-name": model_name,
                    "platform.io/model-revision": model_revision,
                },
            ),
            spec=pod_spec,
        )
        return client.V1Deployment(
            metadata=client.V1ObjectMeta(
                name=instance.runtime_name,
                namespace=self._namespace,
                labels=labels,
            ),
            spec=client.V1DeploymentSpec(
                replicas=instance.replicas,
                selector=client.V1LabelSelector(match_labels=labels),
                template=template,
                strategy=client.V1DeploymentStrategy(
                    type="RollingUpdate",
                    rolling_update=client.V1RollingUpdateDeployment(
                        max_surge=self._settings.model_runtime_max_surge,
                        max_unavailable=0,
                    ),
                ),
            ),
        )

    def _drain_requests_script(self) -> str:
        metrics_url = f"http://127.0.0.1:{self._settings.model_runtime_port}/metrics"
        return (
            "import re,time,urllib.request\n"
            f"url={metrics_url!r}\n"
            "names=('vllm:num_requests_running','vllm:num_requests_waiting',"
            "'vllm:num_requests_swapped')\n"
            "pattern=re.compile(r'^([^\\s{]+)(?:\\{[^}]*\\})?\\s+([-+0-9.eE]+)$')\n"
            "while True:\n"
            " try:\n"
            "  body=urllib.request.urlopen(url,timeout=2).read().decode()\n"
            "  if all('# TYPE '+name+' gauge' in body for name in names):\n"
            "   values={name:[] for name in names}\n"
            "   for line in body.splitlines():\n"
            "    match=pattern.match(line)\n"
            "    if match and match.group(1) in values:\n"
            "     values[match.group(1)].append(float(match.group(2)))\n"
            "   if all(sum(values[name])==0 for name in names): break\n"
            " except Exception: pass\n"
            " time.sleep(1)"
        )


    @staticmethod
    def _labels(revision_id: UUID) -> dict[str, str]:
        return {
            RUNTIME_LABEL: RUNTIME_LABEL_VALUE,
            REVISION_LABEL: revision_id.hex,
        }

    def _gpu_driver_library(
        self,
    ) -> tuple[list[client.V1VolumeMount], list[client.V1Volume]]:
        path = self._settings.kubernetes_gpu_driver_library_path
        if not path:
            return [], []
        return (
            [
                client.V1VolumeMount(
                    name="gpu-driver-library", mount_path=path, read_only=True
                )
            ],
            [
                client.V1Volume(
                    name="gpu-driver-library",
                    host_path=client.V1HostPathVolumeSource(path=path, type="File"),
                )
            ],
        )

    @staticmethod
    def deployment_ready(deployment: client.V1Deployment, replicas: int) -> bool:
        status = deployment.status
        generation = deployment.metadata.generation if deployment.metadata else None
        return bool(
            status is not None
            and status.observed_generation is not None
            and generation is not None
            and status.observed_generation >= generation
            and status.replicas == replicas
            and status.updated_replicas is not None
            and status.updated_replicas >= replicas
            and status.available_replicas is not None
            and status.available_replicas >= replicas
        )

    @staticmethod
    def deployment_serving(deployment: client.V1Deployment) -> bool:
        return bool(
            deployment.status is not None
            and deployment.status.available_replicas is not None
            and deployment.status.available_replicas > 0
        )

    @staticmethod
    def deployment_failure(deployment: client.V1Deployment) -> str | None:
        if (
            deployment.status is None
            or deployment.status.conditions is None
            or deployment.status.observed_generation is None
            or deployment.metadata is None
            or deployment.metadata.generation is None
            or deployment.status.observed_generation < deployment.metadata.generation
        ):
            return None
        for condition in deployment.status.conditions:
            if (
                condition.type == "Progressing"
                and condition.status == "False"
                and condition.message
            ):
                return condition.message
        return None

    async def close(self) -> None:
        if self._gpu_memory_refresh_task is not None:
            self._gpu_memory_refresh_task.cancel()
            await asyncio.gather(self._gpu_memory_refresh_task, return_exceptions=True)
        await self._api_client.close()


def runtime_resource_names(
    revision_id: UUID, namespace: str, cluster_domain: str, port: int
) -> tuple[str, str, str]:
    name = f"model-{revision_id.hex}"
    endpoint = f"http://{name}.{namespace}.svc.{cluster_domain}:{port}/v1"
    return name, name, endpoint
