import argparse
import asyncio

import uvicorn

from app.config import get_settings


def run_api() -> None:
    settings = get_settings()
    uvicorn.run(
        "app.api:app",
        host=settings.host,
        port=settings.port,
        reload=settings.debug,
        log_level="info",
    )


async def run_reconciler() -> None:
    from app.runtime import open_runtime

    settings = get_settings()
    async with open_runtime(settings) as runtime:
        await runtime.model_runtime_controller.reconcile_loop()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "process", choices=("api", "reconciler"), nargs="?", default="api"
    )
    if parser.parse_args().process == "reconciler":
        asyncio.run(run_reconciler())
    else:
        run_api()
