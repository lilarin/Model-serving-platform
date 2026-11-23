from uuid import uuid4

from tortoise.backends.base.client import BaseDBAsyncClient

from models.catalog import ModelModel, ModelVersionModel
from src.schemas.model_publication import ModelPublicationRequest, PublishedModelVersion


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
            existing_model = (
                await ModelModel.filter(
                    tenant_id=request.tenant_id,
                    name=request.model_name,
                )
                .using_db(self._connection)
                .first()
            )
            if existing_model is not None:
                raise ValueError("Model ID conflicts with an existing Catalog model")
            model = await ModelModel.create(
                id=request.model_id,
                tenant_id=request.tenant_id,
                name=request.model_name,
                using_db=self._connection,
            )
        elif model.tenant_id != request.tenant_id or model.name != request.model_name:
            raise ValueError("Catalog model identity is immutable")

        version = await ModelVersionModel.create(
            id=uuid4(),
            model_id=request.model_id,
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
