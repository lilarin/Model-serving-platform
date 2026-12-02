import asyncio
from collections.abc import AsyncIterator
from uuid import UUID

from common.schemas.catalog import DeploymentReference
from common.schemas.inference import (
    ChatMessage,
    TaskAccepted,
    TaskResult,
    TaskStreamEvent,
)

from app.runtime import Runtime


class ServingService:
    def __init__(self, runtime: Runtime) -> None:
        self.runtime = runtime

    async def available_deployments(self, tenant_id: UUID) -> list[DeploymentReference]:
        directory, rates = await asyncio.gather(
            self.runtime.catalog.deployments(tenant_id), self.runtime.billing.rates()
        )
        priced_ids = {rate.deployment_id for rate in rates}
        return [
            deployment
            for deployment in directory
            if deployment.deployment_id in priced_ids
        ]

    async def find_deployment(
        self, tenant_id: UUID, name: str
    ) -> list[DeploymentReference]:
        deployments = await self.available_deployments(tenant_id)
        return [deployment for deployment in deployments if deployment.name == name]

    async def create_task(
        self,
        tenant_id: UUID,
        deployment_id: UUID,
        messages: list[ChatMessage],
        max_completion_tokens: int,
        temperature: float,
        idempotency_key: str,
        stream: bool,
    ) -> TaskAccepted:
        return await self.runtime.inference.create_task(
            tenant_id,
            deployment_id,
            messages,
            max_completion_tokens,
            temperature,
            idempotency_key,
            stream,
        )

    async def result(self, task_id: UUID, tenant_id: UUID) -> TaskResult:
        return await self.runtime.inference.result(task_id, tenant_id)

    async def stream_events(
        self, task_id: UUID, tenant_id: UUID
    ) -> AsyncIterator[TaskStreamEvent]:
        async for event in self.runtime.inference.events(task_id, tenant_id):
            yield event
