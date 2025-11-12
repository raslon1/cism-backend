from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Iterable, Optional, Protocol, Sequence

from domain.tasks.entities import Task
from domain.tasks.enums import TaskPriority, TaskStatus


@dataclass(slots=True)
class TaskFilter:
    """Параметры фильтрации списка задач."""

    status: Optional[TaskStatus] = None
    priority: Optional[TaskPriority] = None
    created_from: Optional[datetime] = None
    created_to: Optional[datetime] = None
    search: Optional[str] = None


@dataclass(slots=True)
class Pagination:
    """Параметры пагинации выборок."""

    limit: int = 20
    offset: int = 0


class TaskRepository(Protocol):
    async def add(self, task: Task) -> None: ...

    async def get(self, task_id: str) -> Optional[Task]: ...

    async def list(self, filters: TaskFilter, pagination: Pagination) -> tuple[Sequence[Task], int]: ...

    async def delete(self, task_id: str) -> None: ...

    async def lock_next_task(self) -> Optional[Task]: ...

    async def save(self, task: Task) -> None: ...


class TaskQueue(Protocol):
    async def publish(self, task: Task) -> None: ...

    async def requeue(self, task: Task) -> None: ...

    async def ack(self, task_id: str, delivery_tag: Optional[int] = None) -> None: ...


class UnitOfWork(Protocol):
    task_repository: TaskRepository

    async def __aenter__(self) -> "UnitOfWork": ...

    async def __aexit__(self, exc_type, exc, tb) -> None: ...

    async def commit(self) -> None: ...

    async def rollback(self) -> None: ...

