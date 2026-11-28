from collections.abc import AsyncGenerator
from contextlib import AbstractAsyncContextManager, asynccontextmanager

from tortoise.transactions import in_transaction

from src.repositories.outbox import OutboxRepository
from src.repositories.reservations import ReservationRepository
from src.repositories.streams import TaskStreamRepository
from src.repositories.tasks import TaskRepository
from src.repositories.unit_of_work import PostgresInferenceUnitOfWork
from src.repositories.usage import UsageRepository
from src.repositories.workers import WorkerTaskRepository


class PostgresInferenceUnitOfWorkFactory:
    def __call__(self) -> AbstractAsyncContextManager[PostgresInferenceUnitOfWork]:
        return self._open()

    @asynccontextmanager
    async def _open(self) -> AsyncGenerator[PostgresInferenceUnitOfWork]:
        async with in_transaction() as connection:
            yield PostgresInferenceUnitOfWork(
                tasks=TaskRepository(connection),
                reservations=ReservationRepository(connection),
                streams=TaskStreamRepository(connection),
                workers=WorkerTaskRepository(),
                outbox=OutboxRepository(connection),
                usage=UsageRepository(connection),
            )
