from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Optional

from domain.tasks.enums import TaskPriority, TaskStatus
from domain.tasks.exceptions import InvalidTaskStateError


@dataclass(slots=True)
class Task:
    """Доменная модель задачи с полями и методами для управления статусами."""

    id: str
    title: str
    description: Optional[str]
    priority: TaskPriority
    status: TaskStatus
    created_at: datetime
    started_at: Optional[datetime] = None
    finished_at: Optional[datetime] = None
    result: Optional[str] = None
    error: Optional[str] = None
    locked: bool = field(default=False, repr=False)

    def mark_pending(self) -> None:
        """Переводит задачу в статус ожидания обработки."""
        if self.status != TaskStatus.NEW:
            raise InvalidTaskStateError(f"Cannot mark task {self.id} as pending from {self.status}")
        self.status = TaskStatus.PENDING

    def mark_in_progress(self) -> None:
        """Устанавливает статус выполнения и фиксирует время начала."""
        if self.status not in {TaskStatus.NEW, TaskStatus.PENDING}:
            raise InvalidTaskStateError(f"Cannot start task {self.id} from {self.status}")
        self.status = TaskStatus.IN_PROGRESS
        self.started_at = datetime.now(UTC)

    def mark_completed(self, result: Optional[str] = None) -> None:
        """Отмечает задачу завершенной и сохраняет результат выполнения."""
        if self.status != TaskStatus.IN_PROGRESS:
            raise InvalidTaskStateError(f"Cannot complete task {self.id} from {self.status}")
        self.status = TaskStatus.COMPLETED
        self.finished_at = datetime.now(UTC)
        self.result = result

    def mark_failed(self, error: str) -> None:
        """Фиксирует ошибку выполнения и переводит задачу в статус FAILED."""
        if self.status not in {TaskStatus.IN_PROGRESS, TaskStatus.PENDING, TaskStatus.NEW}:
            raise InvalidTaskStateError(f"Cannot fail task {self.id} from {self.status}")
        self.status = TaskStatus.FAILED
        self.finished_at = datetime.now(UTC)
        self.error = error

    def cancel(self) -> None:
        """Отменяет задачу, если она еще не завершена."""
        if self.status in {TaskStatus.COMPLETED, TaskStatus.FAILED}:
            raise InvalidTaskStateError("Cannot cancel finished task")
        self.status = TaskStatus.CANCELLED
        self.finished_at = datetime.now(UTC)

