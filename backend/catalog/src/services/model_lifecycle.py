import asyncio

from src.enums.model_runtime import ModelRuntimeState
from src.integrations.mlflow_registry import MLflowRegistry
from src.repositories.runtime import PostgresRuntimeRepository
from src.repositories.unit_of_work import PostgresModelLifecycleUnitOfWork
from src.schemas.model_lifecycle import ModelRemovalRequest


class ModelLifecycleService:
    def __init__(
        self,
        unit_of_work: PostgresModelLifecycleUnitOfWork,
        runtime_repository: PostgresRuntimeRepository,
        registry: MLflowRegistry,
        timeout_seconds: float,
        poll_interval_seconds: float,
    ) -> None:
        self._unit_of_work = unit_of_work
        self._runtime_repository = runtime_repository
        self._registry = registry
        self._timeout_seconds = timeout_seconds
        self._poll_interval_seconds = poll_interval_seconds

    async def disable(self, request: ModelRemovalRequest) -> None:
        async with self._unit_of_work.transaction() as repository:
            revision_ids = await repository.disable(request)
        if not revision_ids:
            return
        loop = asyncio.get_running_loop()
        deadline = loop.time() + self._timeout_seconds
        while True:
            states = [
                (await self._runtime_repository.instance(revision_id)).state
                for revision_id in revision_ids
            ]
            if all(state is ModelRuntimeState.DISABLED for state in states):
                break
            if loop.time() >= deadline:
                raise TimeoutError(
                    "Runtime did not reach DISABLED before the configured timeout; "
                    "local Catalog rows and MLflow artifacts were retained"
                )
            await asyncio.sleep(self._poll_interval_seconds)

    async def remove(self, request: ModelRemovalRequest) -> None:
        await self.disable(request)
        async with self._unit_of_work.transaction() as repository:
            artifacts = await repository.remove(request)
        for artifact in artifacts:
            self._registry.delete_version(
                artifact.registry_name,
                artifact.registry_version,
                artifact.delete_registered_model,
            )
