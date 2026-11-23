from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

from tortoise.transactions import in_transaction

from src.repositories.model_publication import PostgresModelPublicationRepository


class PostgresModelPublicationUnitOfWork:
    @asynccontextmanager
    async def transaction(
        self,
    ) -> AsyncGenerator[PostgresModelPublicationRepository, None]:
        async with in_transaction() as connection:
            yield PostgresModelPublicationRepository(connection)
