from __future__ import annotations

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field, field_serializer, field_validator

from domain.tasks.enums import TaskPriority, TaskStatus


class TaskCreateRequest(BaseModel):
    title: str = Field(..., max_length=255)
    description: Optional[str] = Field(None, max_length=2000)
    priority: TaskPriority = TaskPriority.MEDIUM

    @field_validator("priority", mode="before")
    @classmethod
    def validate_priority(cls, value: object) -> TaskPriority:
        if isinstance(value, TaskPriority):
            return value
        if isinstance(value, str):
            return TaskPriority.from_str(value)
        if isinstance(value, int):
            return TaskPriority(value)
        raise ValueError("Invalid priority value")


class TaskResponse(BaseModel):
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

    model_config = ConfigDict(from_attributes=True)

    @field_serializer("priority")
    def serialize_priority(self, value: TaskPriority) -> str:
        return value.name


class TaskListResponse(BaseModel):
    items: list[TaskResponse]
    total: int
    limit: int
    offset: int


class TaskStatusResponse(BaseModel):
    id: str
    status: TaskStatus

