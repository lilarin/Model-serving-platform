from src.repositories.unit_of_work_factory import PostgresInferenceUnitOfWorkFactory
from src.services.task_operations import InferenceTaskOperations


def inference_task_operations() -> InferenceTaskOperations:
    return InferenceTaskOperations(PostgresInferenceUnitOfWorkFactory())
