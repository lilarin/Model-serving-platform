from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

from tortoise.transactions import in_transaction

from src.repositories.runtime import PostgresRuntimeWriteRepository


class PostgresModelRuntimeUnitOfWork:
    @asynccontextmanager
    async def transaction(
        self,
    ) -> AsyncGenerator[PostgresRuntimeWriteRepository, None]:
        async with in_transaction() as connection:
            yield PostgresRuntimeWriteRepository(connection)
