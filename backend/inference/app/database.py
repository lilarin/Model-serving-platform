from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict
from tortoise.config import AppConfig, DBUrlConfig, TortoiseConfig


class DatabaseSettings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=Path(__file__).resolve().parents[3] / ".env",
        extra="ignore",
        populate_by_name=True,
    )

    database_url: str = Field(alias="PLATFORM_INFERENCE_DATABASE_URL")

    @property
    def database_config(self) -> TortoiseConfig:
        scheme, separator, address = self.database_url.partition("://")
        if scheme == "postgresql+asyncpg":
            scheme = "asyncpg"
        return TortoiseConfig(
            connections={"default": DBUrlConfig(scheme + separator + address)},
            apps={
                "inference": AppConfig(
                    models=["models.tasks", "models.usage", "models.audit"],
                    migrations="migrations",
                )
            },
        )


def database_config(database_url: str) -> TortoiseConfig:
    return DatabaseSettings(database_url=database_url).database_config  # pyright: ignore[reportCallIssue]
