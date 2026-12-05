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
            created_registered_model = False
            try:
                client.get_registered_model(registry_name)
            except MlflowException as error:
                if error.error_code != "RESOURCE_DOES_NOT_EXIST":
                    raise
                client.create_registered_model(registry_name)
                created_registered_model = True

            run_id = None
            try:
                run = client.create_run(
                    experiment_id=experiment_id,
                    tags={"mlflow.runName": f"publish-{registry_name}"},
                )
                run_id = run.info.run_id
                client.log_artifacts(
                    run_id,
                    str(source_directory),
                    artifact_path="model",
                )
                version = client.create_model_version(
                    name=registry_name,
                    source=f"runs:/{run_id}/model",
                    run_id=run_id,
                )
                client.set_terminated(run_id, status="FINISHED")
            except Exception as publication_error:
                rollback_errors = []
                versions_removed = True
                if run_id is not None:
                    try:
                        versions = client.search_model_versions(
                            f"name='{registry_name}'"
                        )
                        for item in versions:
                            if item.run_id == run_id:
                                client.delete_model_version(
                                    registry_name, str(item.version)
                                )
                    except Exception as error:
                        versions_removed = False
                        rollback_errors.append(error)

                    if versions_removed:
                        try:
                            client.set_terminated(run_id, status="FAILED")
                        except Exception as error:
                            rollback_errors.append(error)
                        try:
                            client.delete_run(run_id)
                        except Exception as error:
                            rollback_errors.append(error)

                if created_registered_model and versions_removed:
                    try:
                        if not client.search_model_versions(
                            f"name='{registry_name}'"
                        ):
                            client.delete_registered_model(registry_name)
                    except Exception as error:
                        rollback_errors.append(error)

                if rollback_errors:
                    publication_error.add_note(
                        "MLflow rollback was incomplete: "
                        + "; ".join(str(error) for error in rollback_errors)
                    )
                raise
            return f"models:/{registry_name}/{version.version}"

    def delete_version(
        self,
        registry_name: str,
        registry_version: str,
        delete_registered_model: bool,
    ) -> None:
        with _tracking_environment(self._credentials):
            client = MlflowClient(tracking_uri=self._credentials.publish_tracking_uri)
            other_versions = any(
                str(item.version) != registry_version
                for item in client.search_model_versions(f"name='{registry_name}'")
            )
            version = client.get_model_version(registry_name, registry_version)
            client.delete_model_version(registry_name, registry_version)
            if version.source.startswith("runs:/"):
                run_id = version.source.removeprefix("runs:/").split("/", maxsplit=1)[0]
                client.delete_run(run_id)
            if delete_registered_model and not other_versions:
                client.delete_registered_model(registry_name)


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
