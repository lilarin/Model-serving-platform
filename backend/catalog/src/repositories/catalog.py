from uuid import UUID

from common.schemas.catalog import DeploymentCapabilities
from tortoise.expressions import Q

from models.catalog import (
    DeploymentModel,
    DeploymentRevisionModel,
    ModelModel,
    ModelRuntimeInstanceModel,
    ModelVersionModel,
)
from src.dataclasses.deployment import (
    DeploymentInferenceRecord,
    DeploymentRevisionSnapshot,
    MissingDeploymentRevision,
)
from src.dataclasses.deployment_directory import (
    AdminDeploymentReference,
    DeploymentReference,
)
from src.dataclasses.deployment_summary import (
    DeploymentRuntime,
    DeploymentSummary,
    GenerationDefaults,
    GenerationLimits,
)
from src.dataclasses.model_summary import ModelSummary, ModelVersionSummary
from src.dataclasses.runtime import RuntimeConfiguration, RuntimeNotConfigured
from src.enums.adapter import AdapterKind
from src.enums.model_runtime import ModelRuntimeState


class PostgresCatalogRepository:
    async def get_inference_snapshot_records(
        self, tenant_id: UUID, deployment_id: UUID
    ) -> DeploymentInferenceRecord | None:
        deployment = await DeploymentModel.get_or_none(id=deployment_id)
        if deployment is None or not (
            deployment.tenant_id == tenant_id or deployment.is_public
        ):
            return None
        revision = await DeploymentRevisionModel.get_or_none(
            id=deployment.current_revision_id,
            deployment_id=deployment.id,
        )
        if revision is None:
            snapshot = MissingDeploymentRevision()
        else:
            version = await ModelVersionModel.get_or_none(id=revision.model_version_id)
            if version is None:
                snapshot = MissingDeploymentRevision()
            else:
                runtime = await ModelRuntimeInstanceModel.get_or_none(
                    deployment_revision_id=revision.id
                )
                runtime_snapshot = (
                    RuntimeNotConfigured()
                    if runtime is None
                    else RuntimeConfiguration(
                        enabled=runtime.enabled,
                        state=ModelRuntimeState(runtime.state),
                        endpoint=runtime.endpoint,
                    )
                )
                snapshot = DeploymentRevisionSnapshot(
                    revision_id=revision.id,
                    model_version_id=version.id,
                    artifact_revision=version.artifact_revision,
                    max_input_characters=revision.max_input_characters,
                    max_output_tokens=revision.max_output_tokens,
                    max_temperature=revision.max_temperature,
                    streaming=DeploymentCapabilities.model_validate(
                        revision.capabilities
                    ).streaming,
                    adapter_support=AdapterKind(revision.adapter_support),
                    runtime=runtime_snapshot,
                )
        return DeploymentInferenceRecord(
            deployment_id=deployment.id,
            deployment_name=deployment.name,
            revision=snapshot,
        )

    @staticmethod
    def _summary(
        deployment: DeploymentModel,
        revision: DeploymentRevisionModel,
        version: ModelVersionModel,
    ) -> DeploymentSummary:
        return DeploymentSummary(
            deployment_id=deployment.id,
            name=deployment.name,
            current_revision_id=revision.id,
            model_version_id=version.id,
            generation_limits=GenerationLimits(
                max_input_characters=revision.max_input_characters,
                max_output_tokens=revision.max_output_tokens,
                max_temperature=revision.max_temperature,
            ),
            generation_defaults=GenerationDefaults(
                max_output_tokens=revision.max_output_tokens,
                temperature=revision.max_temperature / 2,
            ),
            capabilities=DeploymentCapabilities.model_validate(revision.capabilities),
            adapter_support=AdapterKind(revision.adapter_support),
        )

    @staticmethod
    def _visible(deployment: DeploymentModel, tenant_id: UUID) -> bool:
        return deployment.tenant_id == tenant_id or deployment.is_public

    async def _ready_details(
        self, deployment: DeploymentModel
    ) -> tuple[DeploymentRevisionModel, ModelVersionModel] | None:
        revision = await DeploymentRevisionModel.get_or_none(
            id=deployment.current_revision_id,
            deployment_id=deployment.id,
        )
        if revision is None:
            return None
        version = await ModelVersionModel.get_or_none(id=revision.model_version_id)
        if version is None:
            return None
        runtime = await ModelRuntimeInstanceModel.get_or_none(
            deployment_revision_id=revision.id,
            enabled=True,
            state=ModelRuntimeState.READY,
        )
        if runtime is None:
            return None
        return revision, version

    async def get_deployment(
        self, tenant_id: UUID, deployment_id: UUID
    ) -> DeploymentSummary:
        deployment = await DeploymentModel.get_or_none(id=deployment_id)
        if deployment is None or not self._visible(deployment, tenant_id):
            raise LookupError(str(deployment_id))
        details = await self._ready_details(deployment)
        if details is None:
            raise LookupError(str(deployment_id))
        return self._summary(deployment, *details)

    async def get_deployment_runtime(
        self, tenant_id: UUID, deployment_id: UUID
    ) -> DeploymentRuntime:
        deployment = await DeploymentModel.get_or_none(id=deployment_id)
        if deployment is None or not self._visible(deployment, tenant_id):
            raise LookupError(str(deployment_id))
        details = await self._ready_details(deployment)
        if details is None:
            raise LookupError(str(deployment_id))
        revision, version = details
        return DeploymentRuntime(
            deployment=self._summary(deployment, revision, version),
            deployment_revision_id=revision.id,
            model_identifier=version.artifact_revision,
            source_uri=version.source_uri,
        )

    async def get_deployment_by_name(
        self, tenant_id: UUID, name: str
    ) -> DeploymentSummary:
        deployments = await DeploymentModel.filter(name=name).order_by("id")
        for deployment in deployments:
            if not self._visible(deployment, tenant_id):
                continue
            details = await self._ready_details(deployment)
            if details is not None:
                return self._summary(deployment, *details)
        raise LookupError(name)

    async def list_deployments(
        self, tenant_id: UUID, page: int, limit: int
    ) -> tuple[list[DeploymentSummary], int]:
        deployments = await DeploymentModel.filter(
            Q(tenant_id=tenant_id) | Q(is_public=True)
        ).order_by("id")
        summaries: list[DeploymentSummary] = []
        for deployment in deployments:
            details = await self._ready_details(deployment)
            if details is not None:
                summaries.append(self._summary(deployment, *details))
        return summaries[(page - 1) * limit : page * limit], len(summaries)

    async def list_public_deployments(
        self, page: int, limit: int
    ) -> tuple[list[DeploymentSummary], int]:
        deployments = await DeploymentModel.filter(is_public=True).order_by(
            "name", "id"
        )
        summaries: list[DeploymentSummary] = []
        for deployment in deployments:
            details = await self._ready_details(deployment)
            if details is not None:
                summaries.append(self._summary(deployment, *details))
        return summaries[(page - 1) * limit : page * limit], len(summaries)

    async def public_deployment_directory(self) -> list[DeploymentReference]:
        deployments = await DeploymentModel.filter(is_public=True).order_by(
            "name", "id"
        )
        references: list[DeploymentReference] = []
        for deployment in deployments:
            revision = await DeploymentRevisionModel.get_or_none(
                id=deployment.current_revision_id,
                deployment_id=deployment.id,
            )
            if revision is not None:
                references.append(
                    DeploymentReference(
                        deployment_id=deployment.id,
                        name=deployment.name,
                        capabilities=DeploymentCapabilities.model_validate(
                            revision.capabilities
                        ),
                    )
                )
        return references

    async def admin_deployment_directory(self) -> list[AdminDeploymentReference]:
        deployments = await DeploymentModel.all().order_by("name", "id")
        return [
            AdminDeploymentReference(
                deployment.id, deployment.name, deployment.is_public
            )
            for deployment in deployments
        ]

    async def tenant_deployment_directory(
        self, tenant_id: UUID
    ) -> list[DeploymentReference]:
        deployments = await DeploymentModel.filter(
            Q(tenant_id=tenant_id) | Q(is_public=True)
        ).order_by("name", "id")
        references: list[DeploymentReference] = []
        for deployment in deployments:
            details = await self._ready_details(deployment)
            if details is not None:
                revision, _ = details
                references.append(
                    DeploymentReference(
                        deployment_id=deployment.id,
                        name=deployment.name,
                        capabilities=DeploymentCapabilities.model_validate(
                            revision.capabilities
                        ),
                    )
                )
        return references

    async def tenant_deployments_by_name(
        self, tenant_id: UUID, name: str
    ) -> list[DeploymentReference]:
        deployments = await DeploymentModel.filter(
            Q(name=name) & (Q(tenant_id=tenant_id) | Q(is_public=True))
        ).order_by("id")
        references: list[DeploymentReference] = []
        for deployment in deployments:
            details = await self._ready_details(deployment)
            if details is not None:
                revision, _ = details
                references.append(
                    DeploymentReference(
                        deployment_id=deployment.id,
                        name=deployment.name,
                        capabilities=DeploymentCapabilities.model_validate(
                            revision.capabilities
                        ),
                    )
                )
        return references

    async def list_models(
        self, tenant_id: UUID, page: int, limit: int
    ) -> tuple[list[ModelSummary], int]:
        deployments = await DeploymentModel.all()
        revisions = await DeploymentRevisionModel.filter(
            deployment_id__in=[deployment.id for deployment in deployments]
        )
        versions = await ModelVersionModel.filter(
            id__in=[revision.model_version_id for revision in revisions]
        )
        public_deployment_ids = {
            deployment.id for deployment in deployments if deployment.is_public
        }
        public_version_ids = {
            revision.model_version_id
            for revision in revisions
            if revision.deployment_id in public_deployment_ids
        }
        public_versions = await ModelVersionModel.filter(id__in=public_version_ids)
        linked_model_ids = {version.model_id for version in versions}
        visible_public_model_ids = {version.model_id for version in public_versions}
        linked_models = await ModelModel.filter(id__in=linked_model_ids).order_by("id")
        models = [
            model
            for model in linked_models
            if model.tenant_id == tenant_id or model.id in visible_public_model_ids
        ]
        return (
            [ModelSummary(model_id=model.id, name=model.name) for model in models][
                (page - 1) * limit : page * limit
            ],
            len(models),
        )

    async def list_versions(
        self, tenant_id: UUID, model_id: UUID, page: int, limit: int
    ) -> tuple[list[ModelVersionSummary], int]:
        versions = await ModelVersionModel.filter(model_id=model_id).order_by("id")
        revisions = await DeploymentRevisionModel.filter(
            model_version_id__in=[version.id for version in versions]
        )
        deployments = await DeploymentModel.filter(
            Q(tenant_id=tenant_id) | Q(is_public=True),
            id__in=[revision.deployment_id for revision in revisions],
        )
        visible_deployment_ids = {deployment.id for deployment in deployments}
        visible_version_ids = {
            revision.model_version_id
            for revision in revisions
            if revision.deployment_id in visible_deployment_ids
        }
        visible_versions = [
            version for version in versions if version.id in visible_version_ids
        ]
        page_versions = visible_versions[(page - 1) * limit : page * limit]
        return (
            [
                ModelVersionSummary(
                    version_id=version.id,
                    model_id=version.model_id,
                    artifact_revision=version.artifact_revision,
                    registry_name=version.registry_name,
                    registry_version=version.registry_version,
                    source_uri=version.source_uri,
                )
                for version in page_versions
            ],
            len(visible_versions),
        )
