from src.integrations.mlflow_registry import MLflowRegistry
from src.repositories.unit_of_work import PostgresModelPublicationUnitOfWork
from src.schemas.model_publication import (
    CatalogDeploymentRequest,
    ModelPublicationRequest,
    PublishedModelVersion,
)


class ModelPublicationService:
    def __init__(
        self,
        registry: MLflowRegistry,
        unit_of_work: PostgresModelPublicationUnitOfWork,
    ) -> None:
        self._registry = registry
        self._unit_of_work = unit_of_work

    async def publish(self, request: ModelPublicationRequest) -> PublishedModelVersion:
        source_uri = self._registry.publish_directory(
            request.source_directory,
            request.registry_name,
        )
        registry_version = source_uri.rsplit("/", maxsplit=1)[-1]
        async with self._unit_of_work.transaction() as repository:
            return await repository.record_version(
                request,
                registry_version,
                source_uri,
            )

    async def publish_with_deployment(
        self,
        request: ModelPublicationRequest,
        deployment: CatalogDeploymentRequest,
    ) -> PublishedModelVersion:
        source_uri = self._registry.publish_directory(
            request.source_directory,
            request.registry_name,
        )
        registry_version = source_uri.rsplit("/", maxsplit=1)[-1]
        try:
            async with self._unit_of_work.transaction() as repository:
                version = await repository.record_version(
                    request,
                    registry_version,
                    source_uri,
                )
                await repository.create_deployment(
                    request, deployment, version.version_id
                )
                return version
        except Exception:
            self._registry.delete_version(
                request.registry_name, registry_version, delete_registered_model=True
            )
            raise
