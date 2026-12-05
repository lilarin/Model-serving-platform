from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

from tortoise.transactions import in_transaction

from src.repositories.model_publication import PostgresModelPublicationRepository
from src.repositories.model_lifecycle import PostgresModelLifecycleRepository


class PostgresModelPublicationUnitOfWork:
    @asynccontextmanager
    async def transaction(
        self,
    ) -> AsyncGenerator[PostgresModelPublicationRepository, None]:
        async with in_transaction() as connection:
            yield PostgresModelPublicationRepository(connection)


class PostgresModelLifecycleUnitOfWork:
    @asynccontextmanager
    async def transaction(
        self,
    ) -> AsyncGenerator[PostgresModelLifecycleRepository, None]:
        async with in_transaction() as connection:
            yield PostgresModelLifecycleRepository(connection)
