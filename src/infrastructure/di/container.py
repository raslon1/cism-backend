from __future__ import annotations

from dishka import Provider, Scope, make_async_container, provide

from application.tasks.service import TaskService
from infrastructure.config.settings import AppSettings, get_settings
from infrastructure.db.session import create_session_factory
from infrastructure.db.uow import SqlAlchemyUnitOfWork
from infrastructure.messaging.task_queue import RabbitMQTaskQueue
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker
from domain.tasks.interfaces import UnitOfWork, TaskQueue


class AppProvider(Provider):
    """Регистрация зависимостей приложения для контейнера Dishka."""

    scope = Scope.APP

    @provide(scope=Scope.APP)
    def settings(self) -> AppSettings:
        return get_settings()

    @provide(scope=Scope.APP)
    def session_factory(self, settings: AppSettings) -> async_sessionmaker[AsyncSession]:
        return create_session_factory(settings)

    task_queue = provide(RabbitMQTaskQueue, provides=TaskQueue, scope=Scope.APP)
    unit_of_work = provide(SqlAlchemyUnitOfWork, provides=UnitOfWork, scope=Scope.REQUEST)
    task_service = provide(TaskService, scope=Scope.REQUEST)


def create_container():
    """Создает и настраивает асинхронный контейнер зависимостей."""
    return make_async_container(AppProvider())

