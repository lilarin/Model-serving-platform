from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

from tortoise.transactions import in_transaction

from src.repositories.outbox import PostgresOutboxRepository


class PostgresIdentityOutboxUnitOfWork:
    def __init__(self, batch_size: int) -> None:
        self._batch_size = batch_size

    @asynccontextmanager
    async def transaction(self) -> AsyncGenerator[PostgresOutboxRepository, None]:
        async with in_transaction():
            yield PostgresOutboxRepository(self._batch_size)
