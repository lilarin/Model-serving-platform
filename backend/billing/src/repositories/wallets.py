from datetime import datetime
from decimal import Decimal
from uuid import UUID

from models.billing import WalletModel
from src.dataclasses.billing import BillingWallet, BillingWalletSummary


class BillingWalletRepository:
    async def ensure(self, tenant_id: UUID, updated_at: datetime) -> BillingWallet:
        row, _ = await WalletModel.get_or_create(  # pyright: ignore[reportUnknownMemberType]
            tenant_id=tenant_id,
            defaults={
                "available_eur": Decimal(0),
                "reserved_eur": Decimal(0),
                "updated_at": updated_at,
            },
        )
        return self._snapshot(row)

    async def ensure_for_update(
        self, tenant_id: UUID, updated_at: datetime
    ) -> BillingWallet:
        await self.ensure(tenant_id, updated_at)
        row = await WalletModel.select_for_update().get(tenant_id=tenant_id)
        return self._snapshot(row)

    async def for_update(self, tenant_id: UUID) -> BillingWallet | None:
        row = await WalletModel.select_for_update().get_or_none(tenant_id=tenant_id)
        return self._snapshot(row) if row is not None else None

    async def get(self, tenant_id: UUID) -> BillingWallet | None:
        row = await WalletModel.get_or_none(tenant_id=tenant_id)
        return self._snapshot(row) if row is not None else None

    async def summaries(self, tenant_ids: list[UUID]) -> list[BillingWalletSummary]:
        rows = await WalletModel.filter(tenant_id__in=tenant_ids)
        summaries = {
            row.tenant_id: BillingWalletSummary(
                tenant_id=row.tenant_id,
                available_eur=row.available_eur,
                reserved_eur=row.reserved_eur,
            )
            for row in rows
        }
        return [
            summaries.get(tenant_id)
            or BillingWalletSummary(
                tenant_id=tenant_id,
                available_eur=Decimal(0),
                reserved_eur=Decimal(0),
            )
            for tenant_id in dict.fromkeys(tenant_ids)
        ]

    async def reserve(
        self, tenant_id: UUID, amount: Decimal, updated_at: datetime
    ) -> None:
        wallet = await self._locked(tenant_id)
        wallet.available_eur -= amount
        wallet.reserved_eur += amount
        wallet.updated_at = updated_at
        await wallet.save()

    async def release(
        self, tenant_id: UUID, amount: Decimal, updated_at: datetime, trial: bool
    ) -> None:
        wallet = await self._locked(tenant_id)
        if not trial:
            wallet.available_eur += amount
            wallet.reserved_eur -= amount
            wallet.updated_at = updated_at
            await wallet.save()

    async def settle(
        self,
        tenant_id: UUID,
        reserved_eur: Decimal,
        released_eur: Decimal,
        updated_at: datetime,
        trial: bool,
    ) -> None:
        wallet = await self._locked(tenant_id)
        if not trial:
            wallet.available_eur += released_eur
            wallet.reserved_eur -= reserved_eur
            wallet.updated_at = updated_at
            await wallet.save()

    async def credit(
        self, tenant_id: UUID, amount: Decimal, updated_at: datetime
    ) -> None:
        wallet = await self._locked(tenant_id)
        wallet.available_eur += amount
        wallet.updated_at = updated_at
        await wallet.save()

    async def _locked(self, tenant_id: UUID) -> WalletModel:
        wallet = await WalletModel.select_for_update().get_or_none(tenant_id=tenant_id)
        if wallet is None:
            raise RuntimeError("locked wallet disappeared during transaction")
        return wallet

    @staticmethod
    def _snapshot(row: WalletModel) -> BillingWallet:
        return BillingWallet(
            available_eur=row.available_eur,
            reserved_eur=row.reserved_eur,
            updated_at=row.updated_at,
        )
