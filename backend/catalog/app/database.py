from pathlib import Path
from urllib.parse import urlsplit, urlunsplit

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict
from tortoise.config import AppConfig, DBUrlConfig, TortoiseConfig


class DatabaseSettings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=Path(__file__).resolve().parents[3] / ".env",
        extra="ignore",
        populate_by_name=True,
    )

    database_url: str = Field(alias="PLATFORM_CATALOG_DATABASE_URL")

    @property
    def database_config(self) -> TortoiseConfig:
        scheme, separator, address = self.database_url.partition("://")
        if scheme == "postgresql+asyncpg":
            scheme = "asyncpg"
        return TortoiseConfig(
            connections={"default": DBUrlConfig(scheme + separator + address)},
            apps={
                "catalog": AppConfig(models=["models.catalog"], migrations="migrations")
            },
        )


def database_config(database_url: str) -> TortoiseConfig:
    return DatabaseSettings(database_url=database_url).database_config  # pyright: ignore[reportCallIssue]


def publish_database_url(database_url: str, publish_port: int) -> str:
    parsed = urlsplit(database_url)
    user_info = parsed.netloc.rsplit("@", 1)[0] + "@" if "@" in parsed.netloc else ""
    return urlunsplit(parsed._replace(netloc=f"{user_info}127.0.0.1:{publish_port}"))
