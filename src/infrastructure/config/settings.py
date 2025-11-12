from __future__ import annotations

from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class AppSettings(BaseSettings):
    """Настройки приложения, загружаемые из переменных окружения и `.env`."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = Field(default="TaskService", alias="APP_NAME")
    app_env: str = Field(default="development", alias="APP_ENV")
    app_host: str = Field(default="0.0.0.0", alias="APP_HOST")
    app_port: int = Field(default=8000, alias="APP_PORT")

    database_url: str | None = Field(default=None, alias="DATABASE_URL")
    postgres_host: str = Field(default="db", alias="POSTGRES_HOST")
    postgres_port: int = Field(default=5432, alias="POSTGRES_PORT")
    postgres_db: str = Field(default="task_service", alias="POSTGRES_DB")
    postgres_user: str = Field(default="task_user", alias="POSTGRES_USER")
    postgres_password: str = Field(default="task_password", alias="POSTGRES_PASSWORD")

    rabbitmq_url_override: str | None = Field(default=None, alias="RABBITMQ_URL")
    rabbitmq_host: str = Field(default="rabbitmq", alias="RABBITMQ_HOST")
    rabbitmq_port: int = Field(default=5672, alias="RABBITMQ_PORT")
    rabbitmq_vhost: str = Field(default="/", alias="RABBITMQ_VHOST")
    rabbitmq_user: str = Field(default="guest", alias="RABBITMQ_USER")
    rabbitmq_password: str = Field(default="guest", alias="RABBITMQ_PASSWORD")
    rabbitmq_task_queue: str = Field(default="tasks", alias="RABBITMQ_TASK_QUEUE")

    log_level: str = Field(default="INFO", alias="LOG_LEVEL")

    worker_prefetch_count: int = Field(default=10, alias="WORKER_PREFETCH_COUNT")
    task_processing_delay_seconds: float = Field(
        default=1.0, alias="TASK_PROCESSING_DELAY_SECONDS"
    )

    @property
    def database_dsn(self) -> str:
        """Формирует DSN для подключения к базе данных."""
        if self.database_url:
            return self.database_url
        return (
            f"postgresql+asyncpg://{self.postgres_user}:{self.postgres_password}"
            f"@{self.postgres_host}:{self.postgres_port}/{self.postgres_db}"
        )

    @property
    def rabbitmq_url(self) -> str:
        """Возвращает URL для подключения к брокеру сообщений RabbitMQ."""
        if self.rabbitmq_url_override:
            return self.rabbitmq_url_override
        return (
            f"amqp://{self.rabbitmq_user}:{self.rabbitmq_password}"
            f"@{self.rabbitmq_host}:{self.rabbitmq_port}/{self.rabbitmq_vhost.lstrip('/')}"
        )

@lru_cache(maxsize=1)
def get_settings() -> AppSettings:
    return AppSettings()

