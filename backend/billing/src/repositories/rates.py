from datetime import datetime
from decimal import Decimal
from uuid import UUID

from models.billing import RateModel
from src.dataclasses.billing import BillingRate


class BillingRateRepository:
    async def get(self, deployment_id: UUID) -> BillingRate | None:
        row = await RateModel.get_or_none(deployment_id=deployment_id)
        return self._snapshot(row) if row is not None else None

    async def list(self) -> list[BillingRate]:
        rows = await RateModel.all().order_by("deployment_id")
        return [self._snapshot(row) for row in rows]

    async def set(
        self,
        deployment_id: UUID,
        input_rate: Decimal,
        output_rate: Decimal,
        updated_at: datetime,
    ) -> None:
        row = await RateModel.get_or_none(deployment_id=deployment_id)
        if row is None:
            await RateModel.create(
                deployment_id=deployment_id,
                input_rate=input_rate,
                output_rate=output_rate,
                updated_at=updated_at,
            )
        else:
            row.input_rate = input_rate
            row.output_rate = output_rate
            row.updated_at = updated_at
            await row.save()

    @staticmethod
    def _snapshot(row: RateModel) -> BillingRate:
        return BillingRate(
            deployment_id=row.deployment_id,
            input_eur_per_million=row.input_rate,
            output_eur_per_million=row.output_rate,
            updated_at=row.updated_at,
        )
