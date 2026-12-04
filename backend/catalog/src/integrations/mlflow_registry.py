import os
from collections.abc import Generator
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path

import httpx
from fastapi import status
from mlflow.exceptions import MlflowException
from mlflow.tracking import MlflowClient


@dataclass(frozen=True)
class MLflowCredentials:
    tracking_uri: str
    publish_tracking_uri: str
    admin_username: str
    admin_password: str
    runtime_username: str
    runtime_password: str


class MLflowRegistry:
    def __init__(self, credentials: MLflowCredentials) -> None:
        self._credentials = credentials

    async def ensure_runtime_reader(self, http: httpx.AsyncClient) -> None:
        tracking_uri = self._credentials.tracking_uri.rstrip("/")
        response = await http.get(
            f"{tracking_uri}/api/2.0/mlflow/users/get",
            params={"username": self._credentials.runtime_username},
            auth=(self._credentials.admin_username, self._credentials.admin_password),
        )
        admin_auth = (
            self._credentials.admin_username,
            self._credentials.admin_password,
        )
        if response.status_code == status.HTTP_404_NOT_FOUND:
            response = await http.post(
                f"{tracking_uri}/api/2.0/mlflow/users/create",
                auth=admin_auth,
                json={
                    "username": self._credentials.runtime_username,
                    "password": self._credentials.runtime_password,
                },
            )
            response.raise_for_status()
            return
        response.raise_for_status()

        response = await http.patch(
            f"{tracking_uri}/api/2.0/mlflow/users/update-password",
            auth=admin_auth,
            json={
                "username": self._credentials.runtime_username,
                "password": self._credentials.runtime_password,
            },
        )
        response.raise_for_status()

    def publish_directory(
        self,
        source_directory: Path,
        registry_name: str,
    ) -> str:
        if not source_directory.is_dir():
            raise ValueError(
                f"Model source directory does not exist: {source_directory}"
            )
        with _tracking_environment(self._credentials):
            client = MlflowClient(tracking_uri=self._credentials.publish_tracking_uri)
            experiment = client.get_experiment_by_name(registry_name)
            if experiment is None:
                experiment_id = client.create_experiment(registry_name)
            else:
                experiment_id = experiment.experiment_id
            try:
                client.get_registered_model(registry_name)
            except MlflowException as error:
                if error.error_code != "RESOURCE_DOES_NOT_EXIST":
                    raise
                client.create_registered_model(registry_name)

            run = client.create_run(
                experiment_id=experiment_id,
                tags={"mlflow.runName": f"publish-{registry_name}"},
            )
            try:
                client.log_artifacts(
                    run.info.run_id,
                    str(source_directory),
                    artifact_path="model",
                )
                version = client.create_model_version(
                    name=registry_name,
                    source=f"runs:/{run.info.run_id}/model",
                    run_id=run.info.run_id,
                )
                client.set_terminated(run.info.run_id, status="FINISHED")
            except Exception:
                client.set_terminated(run.info.run_id, status="FAILED")
                raise
            return f"models:/{registry_name}/{version.version}"


@contextmanager
def _tracking_environment(
    credentials: MLflowCredentials,
) -> Generator[None, None, None]:
    keys = {
        "MLFLOW_TRACKING_URI": credentials.publish_tracking_uri,
        "MLFLOW_TRACKING_USERNAME": credentials.admin_username,
        "MLFLOW_TRACKING_PASSWORD": credentials.admin_password,
    }
    previous = {key: os.environ.get(key) for key in keys}
    os.environ.update(keys)
    try:
        yield
    finally:
        for key, value in previous.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value
