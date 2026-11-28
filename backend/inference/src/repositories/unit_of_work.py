from dataclasses import dataclass

from src.repositories.outbox import OutboxRepository
from src.repositories.reservations import ReservationRepository
from src.repositories.streams import TaskStreamRepository
from src.repositories.tasks import TaskRepository
from src.repositories.usage import UsageRepository
from src.repositories.workers import WorkerTaskRepository


@dataclass(slots=True)
class PostgresInferenceUnitOfWork:
    tasks: TaskRepository
    reservations: ReservationRepository
    streams: TaskStreamRepository
    workers: WorkerTaskRepository
    outbox: OutboxRepository
    usage: UsageRepository
