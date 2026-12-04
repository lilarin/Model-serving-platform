from __future__ import annotations

from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

from tortoise.transactions import in_transaction

from src.repositories.ledger import BillingLedgerRepository
from src.repositories.rates import BillingRateRepository
from src.repositories.reservations import BillingReservationRepository
from src.repositories.trial_quota import TrialQuotaRepository
from src.repositories.usage import BillingUsageRepository
from src.repositories.wallets import BillingWalletRepository


class PostgresBillingUnitOfWork:
    def __init__(self) -> None:
        self.ledger = BillingLedgerRepository()
        self.rates = BillingRateRepository()
        self.reservations = BillingReservationRepository()
        self.trial_quota = TrialQuotaRepository()
        self.wallets = BillingWalletRepository()
        self.usage = BillingUsageRepository()

    @asynccontextmanager
    async def transaction(self) -> AsyncGenerator[PostgresBillingUnitOfWork, None]:
        async with in_transaction():
            yield self
