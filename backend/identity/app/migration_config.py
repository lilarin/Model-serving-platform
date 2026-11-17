from app.database import DatabaseSettings

TORTOISE_ORM = DatabaseSettings().database_config  # pyright: ignore[reportCallIssue]
