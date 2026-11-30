from datetime import UTC, date, datetime, time, timedelta
from decimal import Decimal
from uuid import UUID

from src.dataclasses.usage import (
    DailyUsageRecord,
    UsageCostDayRecord,
    UsageCostSeriesRecord,
    UsageDeploymentRecord,
    UsageRequestRecord,
)
from src.repositories.usage import UsageRepository


class UsageService:
    def __init__(self, repository: UsageRepository, max_page_size: int) -> None:
        self._repository = repository
        self._max_page_size = max_page_size

    async def daily(self, tenant_id: UUID, days: int) -> list[DailyUsageRecord]:
        if days > self._max_page_size:
            raise ValueError("days exceeds configured maximum")
        end = datetime.now(UTC)
        first_day = end.date() - timedelta(days=days - 1)
        start = datetime.combine(first_day, time.min, UTC)
        records = await self._repository.daily(tenant_id, start, end)
        by_day = {record.day: record for record in records}
        return [
            by_day.get(
                first_day + timedelta(days=offset),
                DailyUsageRecord(
                    day=first_day + timedelta(days=offset),
                    requests=0,
                    trial_requests=0,
                    charged_eur=Decimal(0),
                ),
            )
            for offset in range(days)
        ]

    async def models(self, tenant_id: UUID) -> list[UsageDeploymentRecord]:
        return await self._repository.models(tenant_id)

    async def costs(
        self,
        tenant_id: UUID,
        start_date: date,
        end_date: date,
        deployment_ids: list[UUID],
    ) -> tuple[date, date, list[UsageCostSeriesRecord]]:
        start, end = self._range(start_date, end_date)
        series = await self._repository.costs(tenant_id, start, end, deployment_ids)
        dense: list[UsageCostSeriesRecord] = []
        for item in series:
            points_by_day = {point.day: point.charged_eur for point in item.points}
            dense.append(
                UsageCostSeriesRecord(
                    deployment_id=item.deployment_id,
                    deployment_name=item.deployment_name,
                    points=[
                        UsageCostDayRecord(
                            day=start_date + timedelta(days=offset),
                            charged_eur=points_by_day.get(
                                start_date + timedelta(days=offset), Decimal(0)
                            ),
                        )
                        for offset in range((end_date - start_date).days + 1)
                    ],
                )
            )
        return start_date, end_date, dense

    async def requests(
        self,
        tenant_id: UUID,
        page: int,
        limit: int,
        start_date: date | None,
        end_date: date | None,
        deployment_ids: list[UUID],
        search: str | None,
    ) -> tuple[list[UsageRequestRecord], int]:
        if limit > self._max_page_size:
            raise ValueError("limit exceeds configured maximum")
        if (start_date is None) != (end_date is None):
            raise ValueError("start_date and end_date must be provided together")
        start, end = (
            self._range(start_date, end_date)
            if start_date is not None and end_date is not None
            else (None, None)
        )
        return await self._repository.requests(
            tenant_id,
            page,
            limit,
            start,
            end,
            deployment_ids,
            search.strip() or None if search else None,
        )

    async def request(self, tenant_id: UUID, task_id: UUID) -> UsageRequestRecord:
        return await self._repository.request(tenant_id, task_id)

    @staticmethod
    def _range(start_date: date, end_date: date) -> tuple[datetime, datetime]:
        if end_date < start_date:
            raise ValueError("end_date must be on or after start_date")
        return (
            datetime.combine(start_date, time.min, UTC),
            datetime.combine(end_date + timedelta(days=1), time.min, UTC),
        )
