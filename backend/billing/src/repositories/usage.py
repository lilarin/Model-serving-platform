from datetime import datetime
from decimal import Decimal
from uuid import UUID

from tortoise.expressions import Q

from models.billing import UsageRequestModel
from src.dataclasses.usage import BillingUsageRequest


class BillingUsageRepository:
    async def get(self, task_id: UUID, tenant_id: UUID) -> BillingUsageRequest | None:
        row = await UsageRequestModel.get_or_none(task_id=task_id, tenant_id=tenant_id)
        return self._snapshot(row) if row is not None else None

    async def create(
        self,
        task_id: UUID,
        tenant_id: UUID,
        deployment_id: UUID,
        deployment_name: str,
        accepted_at: datetime,
        input_tokens: int,
        trial: bool,
    ) -> None:
        await UsageRequestModel.create(
            task_id=task_id,
            tenant_id=tenant_id,
            deployment_id=deployment_id,
            deployment_name=deployment_name,
            accepted_at=accepted_at,
            status="running",
            input_tokens=input_tokens,
            output_tokens=0,
            charged_eur=Decimal(0),
            trial=trial,
        )

    async def settle(
        self,
        task_id: UUID,
        tenant_id: UUID,
        completed_at: datetime,
        input_tokens: int,
        output_tokens: int,
        charged_eur: Decimal,
    ) -> None:
        await UsageRequestModel.filter(task_id=task_id, tenant_id=tenant_id).update(
            status="succeeded",
            completed_at=completed_at,
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            charged_eur=charged_eur,
        )

    async def fail(
        self, task_id: UUID, tenant_id: UUID, completed_at: datetime
    ) -> None:
        await UsageRequestModel.filter(task_id=task_id, tenant_id=tenant_id).update(
            status="failed", completed_at=completed_at
        )

    async def rows(
        self,
        tenant_id: UUID,
        start: datetime | None = None,
        end: datetime | None = None,
        deployment_ids: list[UUID] | None = None,
        search: str | None = None,
        include_trials: bool = False,
    ) -> list[BillingUsageRequest]:
        query = UsageRequestModel.filter(tenant_id=tenant_id)
        if not include_trials:
            query = query.filter(trial=False)
        if start is not None:
            query = query.filter(accepted_at__gte=start)
        if end is not None:
            query = query.filter(accepted_at__lt=end)
        if deployment_ids:
            query = query.filter(deployment_id__in=deployment_ids)
        if search:
            query = query.filter(self._search(search))
        records = await query.order_by("-accepted_at", "-task_id")
        return [self._snapshot(row) for row in records]

    async def models(self, tenant_id: UUID) -> list[tuple[UUID, str]]:
        rows = (
            await UsageRequestModel.filter(tenant_id=tenant_id, trial=False)
            .distinct()
            .values_list("deployment_id", "deployment_name")
        )
        return sorted(rows, key=lambda row: row[1].casefold())

    async def requests(
        self,
        tenant_id: UUID,
        offset: int,
        limit: int,
        start: datetime | None,
        end: datetime | None,
        deployment_ids: list[UUID],
        search: str | None,
    ) -> tuple[list[BillingUsageRequest], int]:
        query = UsageRequestModel.filter(tenant_id=tenant_id, trial=False)
        if start is not None:
            query = query.filter(accepted_at__gte=start)
        if end is not None:
            query = query.filter(accepted_at__lt=end)
        if deployment_ids:
            query = query.filter(deployment_id__in=deployment_ids)
        if search:
            query = query.filter(self._search(search))
        total = await query.count()
        rows = (
            await query.order_by("-accepted_at", "-task_id").offset(offset).limit(limit)
        )
        return [self._snapshot(row) for row in rows], total

    @staticmethod
    def _search(search: str) -> Q:
        try:
            task_id = UUID(search)
        except ValueError:
            return Q(deployment_name__icontains=search)
        return Q(task_id=task_id) | Q(deployment_name__icontains=search)

    @staticmethod
    def _snapshot(row: UsageRequestModel) -> BillingUsageRequest:
        return BillingUsageRequest(
            task_id=row.task_id,
            deployment_id=row.deployment_id,
            deployment_name=row.deployment_name,
            accepted_at=row.accepted_at,
            completed_at=row.completed_at,
            status=row.status,
            input_tokens=row.input_tokens,
            output_tokens=row.output_tokens,
            charged_eur=row.charged_eur,
            trial=row.trial,
        )
