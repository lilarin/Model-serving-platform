from datetime import UTC, datetime
from decimal import ROUND_HALF_UP, Decimal
from uuid import UUID

from tortoise.backends.base.client import BaseDBAsyncClient
from tortoise.expressions import Q

from models.catalog import (
    DeploymentModel,
    DeploymentRevisionModel,
    ModelRuntimeInstanceModel,
    ModelVersionModel,
)
from src.dataclasses.model_runtime import AdminModelRuntimeView, ModelRuntimeInstance
from src.enums.model_runtime import ModelRuntimeState
from src.schemas.catalog import ModelRuntimeSpec


def _rollout_peak_bytes(
    previous_replicas: int,
    previous_memory_bytes: int,
    replicas: int,
    memory_bytes: int,
    max_surge: int,
) -> int:
    return max(
        previous_replicas * previous_memory_bytes,
        replicas * memory_bytes,
        min(previous_replicas, replicas + max_surge - 1) * previous_memory_bytes
        + memory_bytes,
        min(previous_replicas, max_surge) * previous_memory_bytes
        + replicas * memory_bytes,
    )


class PostgresRuntimeRepository:
    async def spec(self, revision_id: UUID) -> ModelRuntimeSpec:
        revision = await DeploymentRevisionModel.get_or_none(id=revision_id)
        if revision is None:
            raise LookupError(str(revision_id))
        version = await ModelVersionModel.get(id=revision.model_version_id)
        source = version.source_uri
        expected_source = f"models:/{version.registry_name}/{version.registry_version}"
        if (
            not version.registry_version.isdecimal()
            or int(version.registry_version) < 1
            or source != expected_source
        ):
            raise ValueError("model source must pin its numeric MLflow version")
        return ModelRuntimeSpec(
            deployment_revision_id=revision.id,
            model_version_id=version.id,
            model_identifier=version.artifact_revision,
            source_uri=source,
            concurrency_limit=revision.concurrency_limit,
        )

    async def instance(self, revision_id: UUID) -> ModelRuntimeInstance:
        instance = await ModelRuntimeInstanceModel.get_or_none(
            deployment_revision_id=revision_id
        )
        if instance is None:
            raise LookupError(str(revision_id))
        return _runtime_view(instance)

    async def all(self) -> list[ModelRuntimeInstance]:
        instances = await ModelRuntimeInstanceModel.all()
        return [_runtime_view(instance) for instance in instances]

    async def revision_for_deployment(self, deployment_id: UUID) -> UUID:
        deployment = await DeploymentModel.get_or_none(id=deployment_id)
        if (
            deployment is None
            or await DeploymentRevisionModel.get_or_none(
                id=deployment.current_revision_id,
                deployment_id=deployment.id,
            )
            is None
        ):
            raise LookupError(str(deployment_id))
        return deployment.current_revision_id

    async def admin_instances(
        self,
        default_replicas: int,
        max_surge: int,
        default_gpu_memory_gib: Decimal,
        gpu_total_bytes: int | None,
    ) -> list[AdminModelRuntimeView]:
        deployments = await DeploymentModel.all().order_by("name")
        revisions = await DeploymentRevisionModel.filter(
            id__in=[deployment.current_revision_id for deployment in deployments]
        )
        instances = await ModelRuntimeInstanceModel.filter(
            deployment_revision_id__in=[revision.id for revision in revisions]
        )
        revisions_by_id = {revision.id: revision for revision in revisions}
        instances_by_revision = {
            instance.deployment_revision_id: instance for instance in instances
        }
        result: list[AdminModelRuntimeView] = []
        for deployment in deployments:
            revision = revisions_by_id.get(deployment.current_revision_id)
            if revision is None:
                continue
            instance = instances_by_revision.get(revision.id)
            if instance is None:
                current_memory_bytes = int(default_gpu_memory_gib * Decimal(1024**3))
            elif instance.gpu_memory_bytes is not None:
                current_memory_bytes = instance.gpu_memory_bytes
            elif gpu_total_bytes is not None:
                current_memory_bytes = int(
                    Decimal(str(instance.gpu_memory_utilization)) * gpu_total_bytes
                )
            else:
                current_memory_bytes = None
            rollout_memory_gib = None
            if (
                instance is not None
                and instance.rollout_previous_replicas is not None
                and instance.rollout_previous_gpu_memory_bytes is not None
                and current_memory_bytes is not None
            ):
                rollout_memory_gib = Decimal(
                    _rollout_peak_bytes(
                        instance.rollout_previous_replicas,
                        instance.rollout_previous_gpu_memory_bytes,
                        instance.replicas,
                        current_memory_bytes,
                        max_surge,
                    )
                    if instance.enabled
                    else instance.rollout_previous_replicas
                    * instance.rollout_previous_gpu_memory_bytes
                ) / Decimal(1024**3)
            result.append(
                AdminModelRuntimeView(
                    deployment_id=deployment.id,
                    deployment_name=deployment.name,
                    deployment_revision_id=revision.id,
                    enabled=instance.enabled if instance is not None else False,
                    replicas=(
                        instance.replicas if instance is not None else default_replicas
                    ),
                    available_replicas=0,
                    gpu_memory_gib=(
                        Decimal(current_memory_bytes) / Decimal(1024**3)
                        if current_memory_bytes is not None
                        else None
                    ),
                    rollout_gpu_memory_gib=rollout_memory_gib,
                    state=(
                        ModelRuntimeState(instance.state)
                        if instance is not None
                        else ModelRuntimeState.STOPPED
                    ),
                    error_message=(
                        instance.error_message or "" if instance is not None else ""
                    ),
                )
            )
        return result


class PostgresRuntimeWriteRepository:
    def __init__(self, connection: BaseDBAsyncClient) -> None:
        self._connection = connection

    async def ensure(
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
        instance = await (
            ModelRuntimeInstanceModel.select_for_update()
            .using_db(self._connection)
            .get_or_none(deployment_revision_id=revision_id)
        )
        if instance is None:
            await self._lock_gpu_memory_budget()
            instance = await (
                ModelRuntimeInstanceModel.select_for_update()
                .using_db(self._connection)
                .get_or_none(deployment_revision_id=revision_id)
            )
            if instance is None:
                default_gpu_memory_bytes = int(
                    (default_gpu_memory_gib * Decimal(1024**3)).to_integral_value(
                        rounding=ROUND_HALF_UP
                    )
                )
                await self._require_gpu_memory_budget(
                    revision_id,
                    True,
                    default_replicas,
                    default_gpu_memory_bytes,
                    gpu_total_bytes,
                    max_surge,
                    0,
                    0,
                )
                instance = ModelRuntimeInstanceModel(
                    deployment_revision_id=revision_id,
                    runtime_name=runtime_name,
                    service_name=service_name,
                    endpoint=endpoint,
                    enabled=True,
                    replicas=default_replicas,
                    gpu_memory_utilization=default_gpu_memory_bytes / gpu_total_bytes,
                    gpu_memory_bytes=default_gpu_memory_bytes,
                    state=ModelRuntimeState.STARTING,
                    error_message=None,
                    updated_at=datetime.now(UTC),
                )
                await instance.save(using_db=self._connection)
        return _runtime_view(instance)

    async def configure(
        self,
        revision_id: UUID,
        runtime_name: str,
        service_name: str,
        endpoint: str,
        enabled: bool,
        replicas: int,
        max_surge: int,
        gpu_memory_gib: Decimal,
        gpu_total_bytes: int | None,
    ) -> ModelRuntimeInstance:
        gpu_memory_bytes = int(
            (gpu_memory_gib * Decimal(1024**3)).to_integral_value(
                rounding=ROUND_HALF_UP
            )
        )
        if gpu_total_bytes is not None and gpu_memory_bytes > gpu_total_bytes:
            raise ValueError("Per-replica GPU memory cannot exceed GPU capacity")
        if (
            gpu_total_bytes is not None
            and replicas * gpu_memory_bytes > gpu_total_bytes
        ):
            raise ValueError("Replica GPU memory cannot exceed total GPU capacity")
        instance = await (
            ModelRuntimeInstanceModel.select_for_update()
            .using_db(self._connection)
            .get_or_none(deployment_revision_id=revision_id)
        )
        if (
            enabled
            and instance is not None
            and (
                instance.rollout_previous_replicas is not None
                or instance.rollout_previous_gpu_memory_bytes is not None
            )
        ):
            raise ValueError("Wait for the current model rollout to finish")
        previous_replicas = (
            instance.replicas if instance is not None and instance.enabled else 0
        )
        previous_memory_bytes = (
            instance.gpu_memory_bytes
            if instance is not None and instance.gpu_memory_bytes is not None
            else int(Decimal(str(instance.gpu_memory_utilization)) * gpu_total_bytes)
            if instance is not None and instance.enabled and gpu_total_bytes is not None
            else 0
        )
        gpu_memory_utilization = (
            gpu_memory_bytes / gpu_total_bytes
            if gpu_total_bytes is not None
            else instance.gpu_memory_utilization
            if instance is not None
            else 0.0
        )
        previous_enabled = instance is not None and instance.enabled
        changed = instance is None or (
            instance.replicas != replicas
            or previous_memory_bytes != gpu_memory_bytes
            or instance.enabled != enabled
        )
        if enabled:
            assert gpu_total_bytes is not None
            await self._lock_gpu_memory_budget()
            await self._require_gpu_memory_budget(
                revision_id,
                enabled,
                replicas,
                gpu_memory_bytes,
                gpu_total_bytes,
                max_surge,
                previous_replicas if changed and previous_enabled else 0,
                (
                    previous_memory_bytes
                    if changed and previous_enabled
                    else 0
                ),
            )
        if instance is None:
            instance = ModelRuntimeInstanceModel(
                deployment_revision_id=revision_id,
                runtime_name=runtime_name,
                service_name=service_name,
                endpoint=endpoint,
                enabled=enabled,
                replicas=replicas,
                gpu_memory_utilization=gpu_memory_utilization,
                gpu_memory_bytes=gpu_memory_bytes,
                rollout_previous_replicas=None,
                rollout_previous_gpu_memory_bytes=None,
                state=(
                    ModelRuntimeState.STARTING
                    if enabled
                    else ModelRuntimeState.DISABLED
                ),
                error_message=None,
                updated_at=datetime.now(UTC),
            )
        else:
            instance.runtime_name = runtime_name
            instance.service_name = service_name
            instance.endpoint = endpoint
            instance.enabled = enabled
            instance.replicas = replicas
            instance.gpu_memory_utilization = gpu_memory_utilization
            instance.gpu_memory_bytes = gpu_memory_bytes
            if (
                changed
                and previous_replicas
                and instance.rollout_previous_replicas is None
            ):
                instance.rollout_previous_replicas = previous_replicas
                instance.rollout_previous_gpu_memory_bytes = previous_memory_bytes
            elif instance.rollout_previous_replicas is None:
                instance.rollout_previous_gpu_memory_bytes = None
            if not enabled:
                instance.state = ModelRuntimeState.STOPPING
            elif not previous_enabled or instance.state != ModelRuntimeState.READY:
                instance.state = ModelRuntimeState.STARTING
            instance.error_message = None  # pyright: ignore[reportAttributeAccessIssue]
            instance.updated_at = datetime.now(UTC)
        await instance.save(using_db=self._connection)
        return _runtime_view(instance)

    async def _lock_gpu_memory_budget(self) -> None:
        await self._connection.execute_query(  # pyright: ignore[reportUnknownMemberType]
            "SELECT pg_advisory_xact_lock("
            "hashtext('platform.model_runtime.gpu_memory_budget'))"
        )

    async def _require_gpu_memory_budget(
        self,
        revision_id: UUID,
        enabled: bool,
        replicas: int,
        gpu_memory_bytes: int,
        gpu_total_bytes: int,
        max_surge: int,
        previous_replicas: int,
        previous_memory_bytes: int,
    ) -> None:
        if not enabled:
            return
        allocations = await ModelRuntimeInstanceModel.filter(
            Q(enabled=True) | Q(rollout_previous_replicas__not_isnull=True)
        ).using_db(self._connection)
        other_used = Decimal(0)
        for instance in allocations:
            if (
                instance.rollout_previous_replicas is not None
                and instance.deployment_revision_id != revision_id
            ):
                raise ValueError(
                    "Wait for the current model runtime transition to finish"
                )
            if instance.deployment_revision_id != revision_id and instance.enabled:
                current_memory_bytes = (
                    instance.gpu_memory_bytes
                    if instance.gpu_memory_bytes is not None
                    else int(
                        Decimal(str(instance.gpu_memory_utilization)) * gpu_total_bytes
                    )
                )
                other_used += Decimal(instance.replicas) * Decimal(current_memory_bytes)
        peak_usage = other_used + Decimal(
            _rollout_peak_bytes(
                previous_replicas,
                previous_memory_bytes,
                replicas,
                gpu_memory_bytes,
                max_surge,
            )
        )
        if peak_usage > Decimal(gpu_total_bytes):
            over = peak_usage - Decimal(gpu_total_bytes)
            raise ValueError(
                "Model rollout exceeds physical GPU capacity by "
                f"{over / Decimal(1024**3):.2f} GiB. "
                "Reduce replica memory or count, or disable another model."
            )

    async def instance_for_update(self, revision_id: UUID) -> ModelRuntimeInstance:
        instance = await (
            ModelRuntimeInstanceModel.select_for_update()
            .using_db(self._connection)
            .get_or_none(deployment_revision_id=revision_id)
        )
        if instance is None:
            raise LookupError(str(revision_id))
        return _runtime_view(instance)

    async def reconcile_state(
        self,
        revision_id: UUID,
        enabled: bool,
        state: ModelRuntimeState,
        error_message: str,
        finish_rollout: bool = False,
        expected_replicas: int | None = None,
        expected_gpu_memory_utilization: float | None = None,
    ) -> bool:
        instance = await (
            ModelRuntimeInstanceModel.select_for_update()
            .using_db(self._connection)
            .get_or_none(deployment_revision_id=revision_id)
        )
        if instance is None or instance.enabled != enabled:
            return False
        if expected_replicas is not None and (
            instance.replicas != expected_replicas
            or instance.gpu_memory_utilization != expected_gpu_memory_utilization
        ):
            return False
        if finish_rollout:
            instance.rollout_previous_replicas = None
            instance.rollout_previous_gpu_memory_bytes = None
        instance.state = state
        instance.error_message = error_message  # pyright: ignore[reportAttributeAccessIssue]
        instance.updated_at = datetime.now(UTC)
        await instance.save(using_db=self._connection)
        return True

    async def reconcile_failure(
        self,
        revision_id: UUID,
        error_message: str,
        expected_replicas: int,
        expected_gpu_memory_utilization: float,
        serving: bool,
        gpu_total_bytes: int,
    ) -> bool:
        instance = await (
            ModelRuntimeInstanceModel.select_for_update()
            .using_db(self._connection)
            .get_or_none(deployment_revision_id=revision_id)
        )
        if instance is None or not instance.enabled or (
            instance.replicas != expected_replicas
            or instance.gpu_memory_utilization != expected_gpu_memory_utilization
        ):
            return False
        rolled_back = instance.rollout_previous_replicas is not None
        if rolled_back:
            previous_gpu_memory_bytes = instance.rollout_previous_gpu_memory_bytes
            assert previous_gpu_memory_bytes is not None
            instance.replicas = instance.rollout_previous_replicas
            instance.gpu_memory_bytes = previous_gpu_memory_bytes
            instance.gpu_memory_utilization = (
                previous_gpu_memory_bytes / gpu_total_bytes
            )
            instance.rollout_previous_replicas = None
            instance.rollout_previous_gpu_memory_bytes = None
            instance.error_message = (
                f"{error_message}; attempted change failed and previous configuration was retained"
            )
        else:
            instance.enabled = False
            instance.error_message = error_message
        instance.state = (
            ModelRuntimeState.READY
            if rolled_back and serving
            else ModelRuntimeState.FAILED
        )
        instance.updated_at = datetime.now(UTC)
        await instance.save(using_db=self._connection)
        return True

    async def memory_bytes(self, revision_id: UUID, gpu_total_bytes: int) -> int:
        instance = await (
            ModelRuntimeInstanceModel.select_for_update()
            .using_db(self._connection)
            .get_or_none(deployment_revision_id=revision_id)
        )
        if instance is None:
            raise LookupError(str(revision_id))
        if instance.gpu_memory_bytes is None:
            instance.gpu_memory_bytes = int(
                Decimal(str(instance.gpu_memory_utilization)) * gpu_total_bytes
            )
        instance.gpu_memory_utilization = instance.gpu_memory_bytes / gpu_total_bytes
        await instance.save(using_db=self._connection)
        return instance.gpu_memory_bytes

def _runtime_view(instance: ModelRuntimeInstanceModel) -> ModelRuntimeInstance:
    return ModelRuntimeInstance(
        deployment_revision_id=instance.deployment_revision_id,
        runtime_name=instance.runtime_name,
        service_name=instance.service_name,
        endpoint=instance.endpoint,
        enabled=instance.enabled,
        replicas=instance.replicas,
        gpu_memory_utilization=instance.gpu_memory_utilization,
        state=ModelRuntimeState(instance.state),
        error_message=instance.error_message or "",
    )
