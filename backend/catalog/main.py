import argparse
import asyncio
import logging

import uvicorn

from app.config import get_settings


logger = logging.getLogger(__name__)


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
    while True:
        try:
            async with open_runtime(settings) as runtime:
                await runtime.model_runtime_controller.reconcile_loop()
        except asyncio.CancelledError:
            raise
        except Exception:
            logger.exception("Catalog reconciler runtime is unavailable; retrying")
            await asyncio.sleep(settings.poll_interval_seconds)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "process", choices=("api", "reconciler"), nargs="?", default="api"
    )
    if parser.parse_args().process == "reconciler":
        asyncio.run(run_reconciler())
    else:
        run_api()
