from uuid import UUID

from common.enums.runtime import AdapterSupport, RuntimeReadiness
from common.schemas.runtime import (
    DeploymentInferenceContext,
    DeploymentInferenceSnapshot,
    ReadyRuntime,
    RuntimeEndpoint,
    UnavailableRuntime,
)
from pydantic import ValidationError

from src.dataclasses.deployment import (
    MissingDeploymentRevision,
)
from src.dataclasses.deployment_directory import (
    AdminDeploymentReference,
    DeploymentReference,
)
from src.dataclasses.deployment_summary import DeploymentSummary
from src.dataclasses.model_summary import ModelSummary, ModelVersionSummary
from src.dataclasses.runtime import RuntimeConfiguration
from src.enums.model_runtime import ModelRuntimeState
from src.exceptions.catalog import (
    CatalogDeploymentAmbiguous,
    CatalogDeploymentNotFound,
    CatalogRuntimeUnavailable,
)
from src.repositories.catalog import PostgresCatalogRepository


class CatalogService:
    def __init__(self, repository: PostgresCatalogRepository) -> None:
        self._repository = repository

    async def list_deployments(
        self, tenant_id: UUID, page: int, limit: int
    ) -> tuple[list[DeploymentSummary], int]:
        return await self._repository.list_deployments(tenant_id, page, limit)

    async def list_models(
        self, tenant_id: UUID, page: int, limit: int
    ) -> tuple[list[ModelSummary], int]:
        return await self._repository.list_models(tenant_id, page, limit)

    async def list_versions(
        self, tenant_id: UUID, model_id: UUID, page: int, limit: int
    ) -> tuple[list[ModelVersionSummary], int]:
        return await self._repository.list_versions(tenant_id, model_id, page, limit)

    async def list_public_deployments(
        self, page: int, limit: int
    ) -> tuple[list[DeploymentSummary], int]:
        return await self._repository.list_public_deployments(page, limit)

    async def public_deployment_directory(self) -> list[DeploymentReference]:
        return await self._repository.public_deployment_directory()

    async def admin_deployment_directory(self) -> list[AdminDeploymentReference]:
        return await self._repository.admin_deployment_directory()

    async def tenant_deployment_directory(
        self, tenant_id: UUID
    ) -> list[DeploymentReference]:
        return await self._repository.tenant_deployment_directory(tenant_id)

    async def inference_snapshot(
        self, tenant_id: UUID, deployment_id: UUID
    ) -> DeploymentInferenceSnapshot:
        records = await self._repository.get_inference_snapshot_records(
            tenant_id, deployment_id
        )
        if records is None:
            raise CatalogDeploymentNotFound(str(deployment_id))

        revision = records.revision
        if isinstance(revision, MissingDeploymentRevision):
            raise CatalogRuntimeUnavailable(str(deployment_id))

        if isinstance(revision.runtime, RuntimeConfiguration) and (
            revision.runtime.enabled
            and revision.runtime.state is ModelRuntimeState.READY
        ):
            runtime: RuntimeEndpoint = ReadyRuntime(
                schema_version="v1",
                readiness=RuntimeReadiness.READY,
                endpoint=revision.runtime.endpoint,
            )
        else:
            runtime = UnavailableRuntime(
                schema_version="v1", readiness=RuntimeReadiness.NOT_READY
            )

        try:
            return DeploymentInferenceSnapshot(
                schema_version="v1",
                deployment_id=records.deployment_id,
                deployment_name=records.deployment_name,
                deployment_revision_id=revision.revision_id,
                model_version_id=revision.model_version_id,
                artifact_revision=revision.artifact_revision,
                model_identifier=revision.artifact_revision,
                runtime=runtime,
                max_input_characters=revision.max_input_characters,
                max_output_tokens=revision.max_output_tokens,
                max_temperature=revision.max_temperature,
                streaming=revision.streaming,
                adapter_support=AdapterSupport(revision.adapter_support),
            )
        except (ValidationError, ValueError) as error:
            raise CatalogRuntimeUnavailable(str(deployment_id)) from error

    async def inference_context(
        self, tenant_id: UUID, deployment_name: str
    ) -> DeploymentInferenceContext:
        matches = await self._repository.tenant_deployments_by_name(
            tenant_id, deployment_name
        )
        if not matches:
            raise CatalogDeploymentNotFound(deployment_name)
        if len(matches) > 1:
            raise CatalogDeploymentAmbiguous(deployment_name)
        deployment = matches[0]
        snapshot = await self.inference_snapshot(tenant_id, deployment.deployment_id)
        return DeploymentInferenceContext(
            schema_version="v1", snapshot=snapshot, capabilities=deployment.capabilities
        )
