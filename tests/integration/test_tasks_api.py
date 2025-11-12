from typing import Optional

import pytest
from dishka import Provider, Scope, make_async_container, provide
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.main import create_app
from application.tasks.service import TaskService
from domain.tasks.entities import Task
from domain.tasks.interfaces import TaskQueue, UnitOfWork
from infrastructure.config.settings import AppSettings, get_settings
from infrastructure.db.base import Base
from infrastructure.db.session import create_engine
from infrastructure.db.uow import SqlAlchemyUnitOfWork


class DummyQueue(TaskQueue):
    def __init__(self) -> None:
        self.messages: list[str] = []

    async def publish(self, task: Task) -> None:
        self.messages.append(task.id)

    async def requeue(self, task: Task) -> None:  # pragma: no cover - not used in tests
        self.messages.append(task.id)

    async def ack(self, task_id: str, delivery_tag: Optional[int] = None) -> None:  # pragma: no cover
        return None


class TestProvider(Provider):
    scope = Scope.APP
    __test__ = False

    def __init__(self, settings: AppSettings, session_factory, queue: DummyQueue) -> None:
        super().__init__()
        self._settings = settings
        self._session_factory = session_factory
        self._queue = queue

    @provide(scope=Scope.APP)
    def settings(self) -> AppSettings:
        return self._settings

    @provide(scope=Scope.APP)
    def session_factory(self) -> async_sessionmaker[AsyncSession]:
        return self._session_factory

    @provide(scope=Scope.APP, provides=TaskQueue)
    def task_queue(self) -> TaskQueue:
        return self._queue

    unit_of_work = provide(SqlAlchemyUnitOfWork, provides=UnitOfWork, scope=Scope.REQUEST)
    task_service = provide(TaskService, scope=Scope.REQUEST)


@pytest.fixture
async def test_app(tmp_path, monkeypatch):
    db_path = tmp_path / "test.db"
    monkeypatch.setenv("DATABASE_URL", f"sqlite+aiosqlite:///{db_path}")
    monkeypatch.setenv("POSTGRES_HOST", "localhost")
    monkeypatch.setenv("POSTGRES_DB", "test")
    monkeypatch.setenv("POSTGRES_USER", "user")
    monkeypatch.setenv("POSTGRES_PASSWORD", "pass")
    monkeypatch.setenv("POSTGRES_PORT", "5432")
    monkeypatch.setenv("RABBITMQ_URL", "amqp://guest:guest@localhost:5672/")
    monkeypatch.setenv("RABBITMQ_HOST", "localhost")
    monkeypatch.setenv("RABBITMQ_PORT", "5672")
    monkeypatch.setenv("RABBITMQ_VHOST", "/")
    monkeypatch.setenv("RABBITMQ_USER", "guest")
    monkeypatch.setenv("RABBITMQ_PASSWORD", "guest")
    monkeypatch.setenv("RABBITMQ_TASK_QUEUE", "tasks")
    monkeypatch.setenv("APP_ENV", "test")

    get_settings.cache_clear()
    settings = get_settings()

    engine = create_engine(settings)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    session_factory = async_sessionmaker(engine, expire_on_commit=False)
    queue = DummyQueue()
    provider = TestProvider(settings, session_factory, queue)
    container = make_async_container(provider)
    app = create_app(container=container)

    try:
        yield app, queue
    finally:
        await engine.dispose()
        get_settings.cache_clear()


@pytest.mark.asyncio
async def test_create_and_get_task(test_app):
    app, queue = test_app
    async with AsyncClient(app=app, base_url="http://test") as client:
        response = await client.post(
            "/api/v1/tasks",
            json={
                "title": "Integration Task",
                "description": "Process me",
                "priority": "HIGH",
            },
        )
        assert response.status_code == 201
        body = response.json()
        task_id = body["id"]
        assert body["status"] == "PENDING"
        assert queue.messages == [task_id]

        get_response = await client.get(f"/api/v1/tasks/{task_id}")
        assert get_response.status_code == 200
        fetched = get_response.json()
        assert fetched["id"] == task_id


@pytest.mark.asyncio
async def test_list_and_cancel_task(test_app):
    app, queue = test_app
    async with AsyncClient(app=app, base_url="http://test") as client:
        create_resp = await client.post(
            "/api/v1/tasks",
            json={"title": "Cancelable", "description": None, "priority": "LOW"},
        )
        task_id = create_resp.json()["id"]

        list_resp = await client.get("/api/v1/tasks")
        assert list_resp.status_code == 200
        data = list_resp.json()
        assert data["total"] >= 1
        assert any(item["id"] == task_id for item in data["items"])

        cancel_resp = await client.delete(f"/api/v1/tasks/{task_id}")
        assert cancel_resp.status_code == 200
        assert cancel_resp.json()["status"] == "CANCELLED"

        status_resp = await client.get(f"/api/v1/tasks/{task_id}/status")
        assert status_resp.status_code == 200
        assert status_resp.json()["status"] == "CANCELLED"

