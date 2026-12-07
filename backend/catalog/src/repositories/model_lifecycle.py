from decimal import Decimal
from uuid import UUID

from tortoise.backends.base.client import BaseDBAsyncClient

from models.catalog import (
    DeploymentModel,
    DeploymentRevisionModel,
    ModelModel,
    ModelRuntimeInstanceModel,
    ModelVersionModel,
)
from src.dataclasses.model_artifact import ModelArtifact
from src.dataclasses.model_lifecycle import LocalModelDeployment
from src.enums.model_runtime import ModelRuntimeState
from src.schemas.model_lifecycle import ModelRemovalRequest


class PostgresModelLifecycleRepository:
    def __init__(self, connection: BaseDBAsyncClient) -> None:
        self._connection = connection

    async def list_deployments(self) -> list[LocalModelDeployment]:
        deployments = await DeploymentModel.all().using_db(self._connection).order_by(
            "name", "id"
        )
        result: list[LocalModelDeployment] = []
        for deployment in deployments:
            revision = await DeploymentRevisionModel.get_or_none(
                id=deployment.current_revision_id,
                deployment_id=deployment.id,
                using_db=self._connection,
            )
            if revision is None:
                continue
            version = await ModelVersionModel.get_or_none(
                id=revision.model_version_id,
                using_db=self._connection,
            )
            if version is None:
                continue
            model = await ModelModel.get_or_none(
                id=version.model_id,
                using_db=self._connection,
            )
            if model is None:
                continue
            runtime = await ModelRuntimeInstanceModel.get_or_none(
                deployment_revision_id=revision.id,
                using_db=self._connection,
            )
            result.append(
                LocalModelDeployment(
                    model_id=model.id,
                    model_name=model.name,
                    hf_model=version.artifact_revision.rsplit("@", 1)[0],
                    hf_revision=version.artifact_revision.rsplit("@", 1)[-1],
                    deployment_id=deployment.id,
                    deployment_name=deployment.name,
                    runtime_enabled=runtime.enabled if runtime else False,
                    runtime_state=runtime.state if runtime else "unconfigured",
                    replicas=runtime.replicas if runtime else 0,
                    gpu_memory_gib=(
                        float(Decimal(runtime.gpu_memory_bytes or 0) / Decimal(1024**3))
                        if runtime
                        else 0.0
                    ),
                )
            )
        return result

    async def disable(self, request: ModelRemovalRequest) -> list[UUID]:
        deployment = await self._deployment(request)
        revisions = await DeploymentRevisionModel.filter(
            deployment_id=deployment.id
        ).using_db(self._connection)
        runtimes = await ModelRuntimeInstanceModel.filter(
            deployment_revision_id__in=[revision.id for revision in revisions]
        ).using_db(self._connection)
        for runtime in runtimes:
            if runtime.state != ModelRuntimeState.DISABLED:
                runtime.enabled = False
                runtime.state = ModelRuntimeState.STOPPING
                runtime.error_message = None
                await runtime.save(using_db=self._connection)
        return [runtime.deployment_revision_id for runtime in runtimes]

    async def remove(self, request: ModelRemovalRequest) -> list[ModelArtifact]:
        deployment = await self._deployment(request)
        revisions = await DeploymentRevisionModel.filter(
            deployment_id=deployment.id
        ).using_db(self._connection)
        if not revisions:
            raise LookupError(request.deployment_name)

        revision_ids = [revision.id for revision in revisions]
        runtimes = await ModelRuntimeInstanceModel.filter(
            deployment_revision_id__in=revision_ids
        ).using_db(self._connection)
        if any(
            runtime.enabled or runtime.state != ModelRuntimeState.DISABLED
            for runtime in runtimes
        ):
            raise ValueError("Runtime has not reached DISABLED; safe removal is unavailable")

        versions = await ModelVersionModel.filter(
            id__in={revision.model_version_id for revision in revisions}
        ).using_db(self._connection)
        await ModelRuntimeInstanceModel.filter(
            deployment_revision_id__in=revision_ids
        ).using_db(self._connection).delete()
        await DeploymentRevisionModel.filter(id__in=revision_ids).using_db(
            self._connection
        ).delete()
        await deployment.delete(using_db=self._connection)

        unreferenced_versions = [
            version
            for version in versions
            if not await DeploymentRevisionModel.filter(
                model_version_id=version.id
            ).using_db(self._connection).exists()
        ]
        artifacts: dict[tuple[str, str, str], ModelVersionModel] = {}
        for version in unreferenced_versions:
            key = (version.registry_name, version.registry_version, version.source_uri)
            artifacts.setdefault(key, version)
        for version in unreferenced_versions:
            await version.delete(using_db=self._connection)

        for model_id in {version.model_id for version in unreferenced_versions}:
            if not await ModelVersionModel.filter(model_id=model_id).using_db(
                self._connection
            ).exists():
                await ModelModel.filter(id=model_id).using_db(self._connection).delete()

        result: list[ModelArtifact] = []
        for (registry_name, registry_version, source_uri), version in artifacts.items():
            shared_source = await ModelVersionModel.filter(
                registry_name=registry_name,
                registry_version=registry_version,
                source_uri=source_uri,
            ).using_db(self._connection).exists()
            if shared_source:
                continue
            registry_is_referenced = await ModelVersionModel.filter(
                registry_name=registry_name
            ).using_db(self._connection).exists()
            result.append(
                ModelArtifact(
                    registry_name=registry_name,
                    registry_version=registry_version,
                    source_uri=source_uri,
                    delete_registered_model=not registry_is_referenced,
                )
            )
        return result

    async def _deployment(self, request: ModelRemovalRequest) -> DeploymentModel:
        matches = await DeploymentModel.filter(name=request.deployment_name).using_db(
            self._connection
        )
        if not matches:
            raise LookupError(request.deployment_name)
        if len(matches) > 1:
            raise ValueError(f"Deployment name is ambiguous: {request.deployment_name}")
        return await DeploymentModel.select_for_update().using_db(self._connection).get(
            id=matches[0].id
        )
