import argparse
import asyncio

import uvicorn

from app.config import get_settings
from app.runtime import open_worker_runtime
from src.tasks.worker import consume_requests


def run_api() -> None:
    settings = get_settings()
    uvicorn.run(
        "app.api:app",
        host=settings.host,
        port=settings.port,
        reload=settings.debug,
        log_level="info",
    )


async def run_worker() -> None:
    settings = get_settings()
    async with open_worker_runtime(settings) as runtime:
        async with consume_requests(
            runtime.rabbitmq,
            runtime.model_runtime,
            runtime.billing,
            settings.inference_retry_delay_seconds,
            settings.inference_max_attempts,
        ):
            await asyncio.Event().wait()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "process", choices=("api", "worker"), nargs="?", default="api"
    )
    if parser.parse_args().process == "worker":
        asyncio.run(run_worker())
    else:
        run_api()
