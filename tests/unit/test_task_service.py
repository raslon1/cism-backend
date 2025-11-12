import asyncio
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime
from typing import Optional

import pytest

from application.tasks.dto import TaskCreateDTO
from application.tasks.service import TaskService
from domain.tasks.entities import Task
from domain.tasks.enums import TaskPriority, TaskStatus
from domain.tasks.interfaces import Pagination, TaskFilter, TaskQueue, TaskRepository, UnitOfWork


class InMemoryTaskRepository(TaskRepository):
    def __init__(self) -> None:
        self._tasks: dict[str, Task] = {}

    async def add(self, task: Task) -> None:
        self._tasks[task.id] = task

    async def get(self, task_id: str) -> Optional[Task]:
        return self._tasks.get(task_id)

    async def list(self, filters: TaskFilter, pagination: Pagination) -> tuple[Sequence[Task], int]:
        items = list(self._tasks.values())
        if filters.status:
            items = [task for task in items if task.status == filters.status]
        if filters.priority:
            items = [task for task in items if task.priority == filters.priority]
        if filters.search:
            pattern = filters.search.lower()
            items = [
                task
                for task in items
                if pattern in task.title.lower()
                or (task.description and pattern in task.description.lower())
            ]
        total = len(items)
        start = pagination.offset
        end = pagination.offset + pagination.limit
        return items[start:end], total

    async def delete(self, task_id: str) -> None:
        self._tasks.pop(task_id, None)

    async def lock_next_task(self) -> Optional[Task]:
        pending = [
            task
            for task in self._tasks.values()
            if task.status in {TaskStatus.NEW, TaskStatus.PENDING}
        ]
        if not pending:
            return None
        pending.sort(key=lambda t: (-t.priority, t.created_at))
        return pending[0]

    async def save(self, task: Task) -> None:
        self._tasks[task.id] = task


class InMemoryUnitOfWork(UnitOfWork):
    def __init__(self, repository: InMemoryTaskRepository) -> None:
        self._repository = repository
        self.task_repository: Optional[InMemoryTaskRepository] = None
        self.committed = False

    async def __aenter__(self) -> "InMemoryUnitOfWork":
        self.task_repository = self._repository
        return self

    async def __aexit__(self, exc_type, exc, tb) -> None:
        if exc:
            await self.rollback()
        else:
            await self.commit()
        self.task_repository = None

    async def commit(self) -> None:
        self.committed = True

    async def rollback(self) -> None:
        self.committed = False


class InMemoryQueue(TaskQueue):
    def __init__(self) -> None:
        self.published: list[str] = []

    async def publish(self, task: Task) -> None:
        self.published.append(task.id)

    async def requeue(self, task: Task) -> None:  # pragma: no cover - unused in unit tests
        self.published.append(task.id)

    async def ack(self, task_id: str, delivery_tag: Optional[int] = None) -> None:  # pragma: no cover
        return None


@pytest.fixture
def repository() -> InMemoryTaskRepository:
    return InMemoryTaskRepository()


@pytest.fixture
def unit_of_work(repository: InMemoryTaskRepository) -> InMemoryUnitOfWork:
    return InMemoryUnitOfWork(repository)


@pytest.fixture
def queue() -> InMemoryQueue:
    return InMemoryQueue()


@pytest.fixture
def service(unit_of_work: InMemoryUnitOfWork, queue: InMemoryQueue) -> TaskService:
    return TaskService(unit_of_work, queue)


@pytest.mark.asyncio
async def test_create_task(service: TaskService, repository: InMemoryTaskRepository, queue: InMemoryQueue):
    dto = TaskCreateDTO(title="Task", description="Desc", priority=TaskPriority.HIGH)
    created = await service.create_task(dto)

    assert created.status == TaskStatus.PENDING
    assert len(queue.published) == 1
    assert queue.published[0] == created.id
    stored = await repository.get(created.id)
    assert stored is not None
    assert stored.status == TaskStatus.PENDING


@pytest.mark.asyncio
async def test_get_task(service: TaskService, repository: InMemoryTaskRepository):
    dto = TaskCreateDTO(title="Task", description=None, priority=TaskPriority.MEDIUM)
    created = await service.create_task(dto)
    fetched = await service.get_task(created.id)
    assert fetched is not None
    assert fetched.id == created.id


@pytest.mark.asyncio
async def test_list_tasks(service: TaskService):
    for idx in range(3):
        dto = TaskCreateDTO(title=f"Task {idx}", description=None, priority=TaskPriority.MEDIUM)
        await service.create_task(dto)

    result = await service.list_tasks(TaskFilter(), Pagination(limit=10, offset=0))
    assert result.total == 3
    assert len(result.items) == 3


@pytest.mark.asyncio
async def test_cancel_task(service: TaskService, repository: InMemoryTaskRepository):
    dto = TaskCreateDTO(title="Cancelable", description=None, priority=TaskPriority.LOW)
    created = await service.create_task(dto)

    cancelled = await service.cancel_task(created.id)
    assert cancelled is not None
    assert cancelled.status == TaskStatus.CANCELLED

    stored = await repository.get(created.id)
    assert stored is not None
    assert stored.status == TaskStatus.CANCELLED

