from collections.abc import AsyncGenerator
from contextlib import AsyncExitStack, asynccontextmanager

from fastapi import FastAPI
from tortoise.contrib.fastapi import RegisterTortoise

from app.config import Settings, get_settings
from app.database import database_config


@asynccontextmanager
async def lifespan(application: FastAPI) -> AsyncGenerator[None, None]:
    settings = get_settings()
    configure_runtime(application, settings)
    async with AsyncExitStack() as stack:
        await stack.enter_async_context(
            RegisterTortoise(config=database_config(settings.database_url))
        )
        yield


def configure_runtime(application: FastAPI, settings: Settings) -> None:
    application.state.settings = settings
