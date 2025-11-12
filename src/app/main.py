from __future__ import annotations

from fastapi import FastAPI

from app.api.routes.tasks import router as tasks_router
from infrastructure.config.settings import get_settings
from infrastructure.di.container import create_container
from infrastructure.logging.setup import configure_logging
from infrastructure.messaging.task_queue import RabbitMQTaskQueue
from dishka.integrations.fastapi import setup_dishka
from dishka.exceptions import NoFactoryError


def create_app(container=None) -> FastAPI:
    """Создает и настраивает экземпляр FastAPI с подключенным DI-контейнером."""
    settings = get_settings()
    configure_logging(settings.log_level)

    app = FastAPI(
        title=settings.app_name,
        version="0.1.0",
    )

    if container is None:
        container = create_container()
    setup_dishka(container, app)
    app.state.container = container

    app.include_router(tasks_router, prefix="/api/v1")

    @app.on_event("startup")
    async def on_startup() -> None:
        app.state.settings = settings

    @app.on_event("shutdown")
    async def on_shutdown() -> None:
        try:
            queue: RabbitMQTaskQueue = await container.get(RabbitMQTaskQueue)
        except NoFactoryError:
            queue = None
        if queue:
            await queue.close()
        await container.close()

    return app


app = create_app()

