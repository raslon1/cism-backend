from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Optional

from domain.tasks.enums import TaskPriority, TaskStatus


@dataclass(slots=True)
class TaskCreateDTO:
    title: str
    description: Optional[str]
    priority: TaskPriority


@dataclass(slots=True)
class TaskDTO:
    id: str
    title: str
    description: Optional[str]
    priority: TaskPriority
    status: TaskStatus
    created_at: datetime
    started_at: Optional[datetime]
    finished_at: Optional[datetime]
    result: Optional[str]
    error: Optional[str]


@dataclass(slots=True)
class TaskListResult:
    items: list[TaskDTO]
    total: int

