import argparse
import asyncio
import json
from pathlib import Path
from uuid import UUID

from tortoise import Tortoise

from app.config import get_settings
from app.database import database_config, publish_database_url
from src.integrations.mlflow_registry import MLflowCredentials, MLflowRegistry
from src.repositories.unit_of_work import PostgresModelPublicationUnitOfWork
from src.schemas.model_publication import ModelPublicationRequest
from src.services.model_publication import ModelPublicationService


def parse_args() -> ModelPublicationRequest:
    parser = argparse.ArgumentParser(
        description=(
            "Upload a Hugging Face model directory and record its MLflow version "
            "in Catalog."
        )
    )
    parser.add_argument("--source-directory", type=Path, required=True)
    parser.add_argument("--model-id", type=UUID, required=True)
    parser.add_argument("--tenant-id", type=UUID, required=True)
    parser.add_argument("--model-name", required=True)
    parser.add_argument("--model-identifier", required=True)
    parser.add_argument("--registry-name", required=True)
    return ModelPublicationRequest(**vars(parser.parse_args()))


async def publish(request: ModelPublicationRequest) -> None:
    settings = get_settings()
    await Tortoise.init(
        config=database_config(
            publish_database_url(settings.database_url, settings.database_publish_port)
        )
    )
    try:
        registry = MLflowRegistry(
            MLflowCredentials(
                tracking_uri=settings.mlflow_tracking_uri,
                publish_tracking_uri=settings.mlflow_publish_tracking_uri,
                admin_username=settings.mlflow_admin_username,
                admin_password=settings.mlflow_admin_password.get_secret_value(),
                runtime_username=settings.mlflow_runtime_username,
                runtime_password=settings.mlflow_runtime_password.get_secret_value(),
            )
        )
        service = ModelPublicationService(
            registry,
            PostgresModelPublicationUnitOfWork(),
        )
        version = await service.publish(request)
        print(json.dumps(version.model_dump(mode="json"), indent=2))
    finally:
        await Tortoise.close_connections()


def main() -> None:
    asyncio.run(publish(parse_args()))


if __name__ == "__main__":
    main()
