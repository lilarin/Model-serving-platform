from fastapi import FastAPI
from prometheus_fastapi_instrumentator import Instrumentator


def install_metrics(application: FastAPI) -> None:
    instrumentator = Instrumentator(
        excluded_handlers=["/api/v1/metrics"],
        should_group_status_codes=False,
    )
    instrumentator.instrument(application, metric_namespace="platform")
    instrumentator.expose(
        application,
        endpoint="/api/v1/metrics",
        include_in_schema=False,
    )
