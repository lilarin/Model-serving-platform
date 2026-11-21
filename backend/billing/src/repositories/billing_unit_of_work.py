from __future__ import annotations

from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

from tortoise.transactions import in_transaction

from src.repositories.event_inbox import BillingEventInboxRepository
from src.repositories.ledger import BillingLedgerRepository
from src.repositories.outcomes import BillingOutcomeRepository
from src.repositories.rates import BillingRateRepository
from src.repositories.reservations import BillingReservationRepository
from src.repositories.trial_quota import TrialQuotaRepository
from src.repositories.wallets import BillingWalletRepository


class PostgresBillingUnitOfWork:
    def __init__(self) -> None:
        self.inbox = BillingEventInboxRepository()
        self.ledger = BillingLedgerRepository()
        self.outcomes = BillingOutcomeRepository()
        self.rates = BillingRateRepository()
        self.reservations = BillingReservationRepository()
        self.trial_quota = TrialQuotaRepository()
        self.wallets = BillingWalletRepository()

    @asynccontextmanager
    async def transaction(self) -> AsyncGenerator[PostgresBillingUnitOfWork, None]:
        async with in_transaction():
            yield self
