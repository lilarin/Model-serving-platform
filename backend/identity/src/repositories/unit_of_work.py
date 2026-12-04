from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

from tortoise.transactions import in_transaction

from src.repositories.identity_writes import PostgresIdentityWriteRepository


class PostgresIdentityUnitOfWork:
    @asynccontextmanager
    async def transaction(
        self,
    ) -> AsyncGenerator[PostgresIdentityWriteRepository, None]:
        async with in_transaction():
            yield PostgresIdentityWriteRepository()
