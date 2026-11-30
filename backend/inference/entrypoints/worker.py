from typing import cast

import httpx
from arq.connections import RedisSettings
from arq.worker import func
from tortoise import Tortoise

from app.config import get_settings
from app.database import database_config
from entrypoints.task_operations import inference_task_operations
from src.integrations.runtime import RuntimeClient
from src.tasks.worker import process_task

settings = get_settings()


async def startup(ctx: dict[str, object]) -> None:
    await Tortoise.init(config=database_config(settings.database_url))
    client = httpx.AsyncClient(timeout=settings.request_timeout_seconds)
    ctx["settings"] = settings
    ctx["operations"] = inference_task_operations()
    ctx["runtime"] = RuntimeClient(client)
    ctx["http_client"] = client


async def shutdown(ctx: dict[str, object]) -> None:
    await cast(httpx.AsyncClient, ctx["http_client"]).aclose()
    await Tortoise.close_connections()


class WorkerSettings:
    functions = [func(process_task)]
    redis_settings = RedisSettings.from_dsn(settings.redis_url)
    max_jobs = 1
    job_timeout = settings.worker_job_timeout_seconds
    on_startup = startup
    on_shutdown = shutdown
