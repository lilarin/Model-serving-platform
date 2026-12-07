import asyncio
import logging
from dataclasses import replace
from decimal import Decimal
from uuid import UUID

from common.schemas.runtime import RuntimeTokenizeRequest, RuntimeTokenizeResponse

from src.dataclasses.model_runtime import (
    AdminModelRuntimesView,
    AdminModelRuntimeView,
    GpuMemory,
    ModelRuntimeInstance,
    RuntimeActivationResult,
)
from src.enums.model_runtime import ModelRuntimeState
from src.exceptions.catalog import TokenizationError
from src.integrations.kubernetes_runtime import KubernetesModelRuntime
from src.integrations.runtime_tokenizer import HttpRuntimeTokenizer
from src.repositories.runtime import PostgresRuntimeRepository
from src.repositories.runtime_unit_of_work import PostgresModelRuntimeUnitOfWork
from src.schemas.catalog import RuntimeConfigurationCommand

logger = logging.getLogger(__name__)


class ModelRuntimeController:
    def __init__(
        self,
        repository: PostgresRuntimeRepository,
        unit_of_work: PostgresModelRuntimeUnitOfWork,
        runtime: KubernetesModelRuntime,
        model_start_timeout_seconds: float,
        poll_interval_seconds: float,
        model_runtime_replicas: int,
        model_runtime_max_surge: int,
        model_runtime_gpu_memory_gib: Decimal,
        tokenizer: HttpRuntimeTokenizer,
    ) -> None:
        self._repository = repository
        self._unit_of_work = unit_of_work
        self._runtime = runtime
        self._model_start_timeout_seconds = model_start_timeout_seconds
        self._poll_interval_seconds = poll_interval_seconds
        self._model_runtime_replicas = model_runtime_replicas
        self._model_runtime_max_surge = model_runtime_max_surge
        self._model_runtime_gpu_memory_gib = model_runtime_gpu_memory_gib
        self._tokenizer = tokenizer
        self._locks: dict[UUID, asyncio.Lock] = {}

    async def _ensure_instance(
        self,
        revision_id: UUID,
        runtime_name: str,
        service_name: str,
        endpoint: str,
        default_replicas: int,
        max_surge: int,
        default_gpu_memory_gib: Decimal,
        gpu_total_bytes: int,
    ) -> ModelRuntimeInstance:
        async with self._unit_of_work.transaction() as repository:
            return await repository.ensure(
                revision_id,
                runtime_name,
                service_name,
                endpoint,
                default_replicas,
                max_surge,
                default_gpu_memory_gib,
                gpu_total_bytes,
            )

    async def _configure_instance(
        self,
        revision_id: UUID,
        runtime_name: str,
        service_name: str,
        endpoint: str,
        enabled: bool,
        replicas: int,
        max_surge: int,
        gpu_memory_gib: Decimal,
        gpu_total_bytes: int,
    ) -> ModelRuntimeInstance:
        async with self._unit_of_work.transaction() as repository:
            return await repository.configure(
                revision_id,
                runtime_name,
                service_name,
                endpoint,
                enabled,
                replicas,
                max_surge,
                gpu_memory_gib,
                gpu_total_bytes,
            )

    async def _memory_bytes(self, revision_id: UUID, gpu_total_bytes: int) -> int:
        async with self._unit_of_work.transaction() as repository:
            return await repository.memory_bytes(revision_id, gpu_total_bytes)

    async def reconcile(self) -> None:
        instances = await self._repository.all()
        if not instances:
            return
        memory_error: Exception | None = None
        try:
            memory = await self._runtime.gpu_memory()
        except self._runtime.api_error_types + (RuntimeError, TimeoutError) as error:
            memory = None
            memory_error = error
        for listed_instance in instances:
            revision_id = listed_instance.deployment_revision_id
            if not listed_instance.enabled:
                await self._reconcile_disabled(listed_instance)
                continue
            if memory_error is not None:
                await self._reconcile_state(
                    revision_id,
                    True,
                    ModelRuntimeState.FAILED,
                    f"{type(memory_error).__name__}: {memory_error}",
                )
                continue
            assert memory is not None
            instance: ModelRuntimeInstance | None = listed_instance
            try:
                await self._memory_bytes(revision_id, memory.total_bytes)
                spec = await self._repository.spec(revision_id)
                async with self._unit_of_work.transaction() as repository:
                    instance = await repository.instance_for_update(revision_id)
                    if not instance.enabled:
                        continue
                    await self._runtime.ensure(spec, instance)
                deployment = await self._runtime.deployment_status(
                    instance.runtime_name, instance.replicas
                )
                if deployment.failure:
                    await self._reconcile_failure(
                        instance,
                        deployment.failure,
                        deployment.serving,
                        memory.total_bytes,
                    )
                    continue
                ready = deployment.ready and await self._tokenizer.is_model_ready(
                    instance.endpoint, spec.model_identifier
                )
                serving = deployment.serving and await self._tokenizer.is_model_ready(
                    instance.endpoint, spec.model_identifier
                )
                state = (
                    ModelRuntimeState.READY
                    if ready
                    else ModelRuntimeState.STARTING
                )
                message = (
                    "Replacement replicas are starting; current replicas remain active"
                    if serving and not ready and not instance.error_message
                    else ""
                )
                await self._reconcile_state(
                    revision_id,
                    True,
                    state,
                    message,
                    finish_rollout=ready,
                    expected_instance=instance,
                )
            except self._runtime.api_error_types + (RuntimeError, ValueError) as error:
                logger.exception("Could not reconcile model runtime")
                await self._reconcile_state(
                    revision_id,
                    True,
                    ModelRuntimeState.FAILED,
                    f"{type(error).__name__}: {error}",
                    expected_instance=instance,
                )

    async def _reconcile_disabled(self, listed_instance: ModelRuntimeInstance) -> None:
        revision_id = listed_instance.deployment_revision_id
        try:
            async with self._unit_of_work.transaction() as repository:
                instance = await repository.instance_for_update(revision_id)
                if instance.enabled:
                    return
                await self._runtime.scale_to_zero(instance.runtime_name)
        except LookupError:
            return
        except self._runtime.api_error_types as error:
            if not self._runtime.is_not_found(error):
                logger.exception("Could not scale down disabled model runtime")
                await self._reconcile_state(
                    revision_id,
                    False,
                    ModelRuntimeState.FAILED,
                    listed_instance.error_message or str(error),
                )
                return
        try:
            await self._runtime.wait_scaled_down(listed_instance.runtime_name)
        except self._runtime.api_error_types + (TimeoutError,) as error:
            if not self._runtime.is_not_found(error):
                logger.exception("Could not wait for disabled model runtime")
                await self._reconcile_state(
                    revision_id,
                    False,
                    ModelRuntimeState.FAILED,
                    listed_instance.error_message or str(error),
                )
                return
        await self._reconcile_state(
            revision_id,
            False,
            ModelRuntimeState.DISABLED,
            None,
            finish_rollout=True,
        )

    async def _reconcile_failure(
        self,
        instance: ModelRuntimeInstance,
        error_message: str,
        serving: bool,
        gpu_total_bytes: int,
    ) -> None:
        async with self._unit_of_work.transaction() as repository:
            await repository.reconcile_failure(
                instance.deployment_revision_id,
                error_message,
                instance.replicas,
                instance.gpu_memory_utilization,
                serving,
                gpu_total_bytes,
            )

    async def _reconcile_state(
        self,
        revision_id: UUID,
        enabled: bool,
        state: ModelRuntimeState,
        error_message: str,
        finish_rollout: bool = False,
        expected_instance: ModelRuntimeInstance | None = None,
    ) -> None:
        async with self._unit_of_work.transaction() as repository:
            await repository.reconcile_state(
                revision_id,
                enabled,
                state,
                error_message,
                finish_rollout,
                expected_instance.replicas if expected_instance else None,
                (
                    expected_instance.gpu_memory_utilization
                    if expected_instance
                    else None
                ),
            )

    async def reconcile_loop(self) -> None:
        await self.reconcile()
        while True:
            await asyncio.sleep(self._poll_interval_seconds)
            await self.reconcile()

    async def gpu_memory(self) -> GpuMemory:
        return await self._runtime.gpu_memory()

    async def admin_runtimes(self) -> AdminModelRuntimesView:
        memory, memory_error, memory_refreshing = self._runtime.gpu_memory_snapshot()
        deployments = await self._repository.admin_instances(
            self._model_runtime_replicas,
            self._model_runtime_max_surge,
            self._model_runtime_gpu_memory_gib,
            memory.total_bytes if memory is not None else None,
        )
        for index, deployment in enumerate(deployments):
            runtime_name, _, _ = self._runtime.resource_names(
                deployment.deployment_revision_id
            )
            try:
                status = await self._runtime.deployment_status(
                    runtime_name, deployment.replicas
                )
            except self._runtime.api_error_types as error:
                if not self._runtime.is_not_found(error):
                    raise
                available_replicas = 0
            else:
                available_replicas = status.available_replicas
            deployments[index] = replace(
                deployment, available_replicas=available_replicas
            )
        return AdminModelRuntimesView(
            gpu_memory=memory,
            gpu_memory_error=memory_error,
            gpu_memory_refreshing=memory_refreshing,
            deployments=deployments,
        )

    async def configure_deployment(
        self, deployment_id: UUID, request: RuntimeConfigurationCommand
    ) -> AdminModelRuntimeView:
        revision_id = await self._repository.revision_for_deployment(deployment_id)
        await self.configure(revision_id, request)
        runtimes = await self.admin_runtimes()
        return next(
            runtime
            for runtime in runtimes.deployments
            if runtime.deployment_id == deployment_id
        )

    async def activate(self, revision_id: UUID) -> RuntimeActivationResult:
        lock = self._locks.setdefault(revision_id, asyncio.Lock())
        async with lock:
            try:
                memory = await self._runtime.gpu_memory()
            except self._runtime.api_error_types + (
                RuntimeError,
                TimeoutError,
            ) as error:
                return RuntimeActivationResult(
                    state=ModelRuntimeState.FAILED,
                    message=f"GPU memory discovery failed: {error}",
                )
            runtime_name, service_name, endpoint = self._runtime.resource_names(
                revision_id
            )
            try:
                instance = await self._ensure_instance(
                    revision_id,
                    runtime_name,
                    service_name,
                    endpoint,
                    self._model_runtime_replicas,
                    self._model_runtime_max_surge,
                    self._model_runtime_gpu_memory_gib,
                    memory.total_bytes,
                )
                await self._memory_bytes(revision_id, memory.total_bytes)
                instance = await self._repository.instance(revision_id)
            except ValueError as error:
                return RuntimeActivationResult(
                    state=ModelRuntimeState.FAILED, message=str(error)
                )
            if not instance.enabled:
                return RuntimeActivationResult(
                    state=ModelRuntimeState.DISABLED,
                    message="This model deployment is disabled",
                )
            try:
                spec = await self._repository.spec(revision_id)
                try:
                    deployment = await self._runtime.deployment_status(
                        instance.runtime_name, instance.replicas
                    )
                except self._runtime.api_error_types as error:
                    if self._runtime.is_not_found(error):
                        return RuntimeActivationResult(
                            state=ModelRuntimeState.STARTING
                        )
                    raise
                if deployment.failure is not None:
                    await self._reconcile_failure(
                        instance,
                        deployment.failure,
                        deployment.serving,
                        memory.total_bytes,
                    )
                    reconciled_instance = await self._repository.instance(revision_id)
                    return RuntimeActivationResult(
                        state=reconciled_instance.state,
                        endpoint=(
                            reconciled_instance.endpoint
                            if reconciled_instance.state is ModelRuntimeState.READY
                            else ""
                        ),
                        message=deployment.failure,
                    )
                if not deployment.ready:
                    serving = (
                        deployment.serving
                        and await self._tokenizer.is_model_ready(
                            instance.endpoint, spec.model_identifier
                        )
                    )
                    state = (
                        ModelRuntimeState.READY
                        if serving
                        else ModelRuntimeState.STARTING
                    )
                    return RuntimeActivationResult(
                        state=state,
                        endpoint=instance.endpoint if serving else "",
                    )
                if not await self._tokenizer.is_model_ready(
                    instance.endpoint, spec.model_identifier
                ):
                    return RuntimeActivationResult(state=ModelRuntimeState.STARTING)
            except self._runtime.api_error_types + (
                RuntimeError,
                ValueError,
            ):
                logger.exception("Kubernetes model runtime activation failed")
                state = ModelRuntimeState.FAILED
                return RuntimeActivationResult(
                    state=state,
                    endpoint=(
                        instance.endpoint if state is ModelRuntimeState.READY else ""
                    ),
                    message="Kubernetes model runtime could not be started",
                )
            return RuntimeActivationResult(
                state=ModelRuntimeState.READY, endpoint=instance.endpoint
            )

    async def configure(
        self, revision_id: UUID, request: RuntimeConfigurationCommand
    ) -> ModelRuntimeInstance:
        lock = self._locks.setdefault(revision_id, asyncio.Lock())
        async with lock:
            runtime_name, service_name, endpoint = self._runtime.resource_names(
                revision_id
            )
            memory, _, _ = self._runtime.gpu_memory_snapshot()
            if request.enabled and memory is None:
                raise RuntimeError("GPU memory is not available yet")
            instance = await self._configure_instance(
                revision_id,
                runtime_name,
                service_name,
                endpoint,
                request.enabled,
                request.replicas,
                self._model_runtime_max_surge,
                request.gpu_memory_gib,
                memory.total_bytes if memory is not None else None,
            )
            return instance

    async def tokenize(
        self, request: RuntimeTokenizeRequest
    ) -> RuntimeTokenizeResponse:
        loop = asyncio.get_running_loop()
        deadline = loop.time() + self._model_start_timeout_seconds
        while True:
            activation = await self.activate(request.deployment_revision_id)
            if activation.state is ModelRuntimeState.READY:
                break
            if activation.state in (
                ModelRuntimeState.DISABLED,
                ModelRuntimeState.FAILED,
            ):
                raise TokenizationError(
                    activation.message or "model runtime is unavailable"
                )
            if loop.time() >= deadline:
                raise TokenizationError("model runtime startup timed out")
            await asyncio.sleep(self._poll_interval_seconds)

        instance = await self._repository.instance(request.deployment_revision_id)
        spec = await self._repository.spec(request.deployment_revision_id)
        return await self._tokenizer.tokenize(
            instance.endpoint,
            spec.model_identifier,
            request,
        )
