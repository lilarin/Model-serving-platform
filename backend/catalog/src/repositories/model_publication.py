from uuid import UUID, uuid4
from datetime import UTC, datetime

from tortoise.backends.base.client import BaseDBAsyncClient

from models.catalog import (
    DeploymentModel,
    DeploymentRevisionModel,
    ModelModel,
    ModelRuntimeInstanceModel,
    ModelVersionModel,
)
from src.schemas.model_publication import (
    CatalogDeploymentRequest,
    ModelPublicationRequest,
    PublishedModelVersion,
)
from src.enums.model_runtime import ModelRuntimeState


class PostgresModelPublicationRepository:
    def __init__(self, connection: BaseDBAsyncClient) -> None:
        self._connection = connection

    async def record_version(
        self,
        request: ModelPublicationRequest,
        registry_version: str,
        source_uri: str,
    ) -> PublishedModelVersion:
        model = await (
            ModelModel.select_for_update()
            .using_db(self._connection)
            .get_or_none(id=request.model_id)
        )
        if model is None:
            existing_model = await (
                ModelModel.filter(
                    tenant_id=request.tenant_id,
                    name=request.model_name,
                )
                .using_db(self._connection)
                .first()
            )
            model = existing_model or await ModelModel.create(
                id=request.model_id,
                tenant_id=request.tenant_id,
                name=request.model_name,
                using_db=self._connection,
            )
        elif model.tenant_id != request.tenant_id or model.name != request.model_name:
            raise ValueError("Catalog model identity is immutable")
        version = await ModelVersionModel.create(
            id=uuid4(),
            model_id=model.id,
            artifact_revision=request.model_identifier,
            registry_name=request.registry_name,
            registry_version=registry_version,
            source_uri=source_uri,
            using_db=self._connection,
        )
        return PublishedModelVersion(
            version_id=version.id,
            model_id=version.model_id,
            artifact_revision=version.artifact_revision,
            registry_name=version.registry_name,
            registry_version=version.registry_version,
            source_uri=version.source_uri,
        )

    async def create_deployment(
        self,
        request: ModelPublicationRequest,
        deployment: CatalogDeploymentRequest,
        version_id: UUID,
    ) -> None:
        if (
            await DeploymentModel.filter(name=deployment.deployment_name)
            .using_db(self._connection)
            .exists()
        ):
            raise ValueError(
                f"Deployment name already exists: {deployment.deployment_name}"
            )
        if await DeploymentRevisionModel.get_or_none(
            id=deployment.deployment_revision_id,
            using_db=self._connection,
        ) is not None:
            raise ValueError("Deployment revision ID already exists")
        await DeploymentModel.create(
            id=deployment.deployment_id,
            tenant_id=request.tenant_id,
            name=deployment.deployment_name,
            current_revision_id=deployment.deployment_revision_id,
            is_public=deployment.is_public,
            using_db=self._connection,
        )
        await DeploymentRevisionModel.create(
            id=deployment.deployment_revision_id,
            deployment_id=deployment.deployment_id,
            model_version_id=version_id,
            max_input_characters=deployment.max_input_characters,
            max_output_tokens=deployment.max_output_tokens,
            max_temperature=deployment.max_temperature,
            capabilities=deployment.capabilities,
            adapter_support=deployment.adapter_support,
            concurrency_limit=deployment.concurrency_limit,
            using_db=self._connection,
        )
        await ModelRuntimeInstanceModel.create(
            deployment_revision_id=deployment.deployment_revision_id,
            runtime_name=deployment.runtime_name,
            service_name=deployment.service_name,
            endpoint=deployment.runtime_endpoint,
            enabled=False,
            replicas=deployment.runtime_replicas,
            gpu_memory_utilization=0,
            gpu_memory_bytes=deployment.runtime_gpu_memory_bytes,
            rollout_previous_replicas=None,
            rollout_previous_gpu_memory_bytes=None,
            state=ModelRuntimeState.DISABLED,
            error_message=None,
            updated_at=datetime.now(UTC),
            using_db=self._connection,
        )
