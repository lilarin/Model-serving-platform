from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

from tortoise.transactions import in_transaction

from src.repositories.identity_writes import PostgresIdentityWriteRepository
from src.repositories.outbox_writes import PostgresIdentityOutboxWriteRepository


class PostgresIdentityUnitOfWork:
    @asynccontextmanager
    async def transaction(
        self,
    ) -> AsyncGenerator[
        tuple[PostgresIdentityWriteRepository, PostgresIdentityOutboxWriteRepository],
        None,
    ]:
        async with in_transaction():
            yield (
                PostgresIdentityWriteRepository(),
                PostgresIdentityOutboxWriteRepository(),
            )
