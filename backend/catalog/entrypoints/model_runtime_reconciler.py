import asyncio

import httpx

from app.config import get_settings
from app.runtime import open_runtime
from src.integrations.mlflow_registry import MLflowCredentials, MLflowRegistry


async def run() -> None:
    settings = get_settings()
    async with open_runtime(settings) as runtime:
        async with httpx.AsyncClient(
            timeout=settings.request_timeout_seconds
        ) as registry_http:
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
            await registry.ensure_runtime_reader(registry_http)
        await runtime.model_runtime_controller.reconcile()
        await runtime.model_runtime_controller.reconcile_loop()


def main() -> None:
    asyncio.run(run())


if __name__ == "__main__":
    main()
