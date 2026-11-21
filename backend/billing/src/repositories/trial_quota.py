from datetime import date
from uuid import UUID

from tortoise.expressions import F

from models.billing import TrialDayModel
from src.dataclasses.reservation import TrialDay


class TrialQuotaRepository:
    async def for_update(self, tenant_id: UUID, usage_date: date) -> TrialDay:
        await TrialDayModel.get_or_create(  # pyright: ignore[reportUnknownMemberType]
            tenant_id=tenant_id, usage_date=usage_date, defaults={"request_count": 0}
        )
        row = await TrialDayModel.select_for_update().get(
            tenant_id=tenant_id, usage_date=usage_date
        )
        return TrialDay(usage_date=row.usage_date, request_count=row.request_count)

    async def increment(self, tenant_id: UUID, usage_date: date) -> None:
        await TrialDayModel.filter(tenant_id=tenant_id, usage_date=usage_date).update(
            request_count=F("request_count") + 1
        )
