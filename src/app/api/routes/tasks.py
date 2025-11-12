from __future__ import annotations

from datetime import datetime
from typing import Annotated, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from dishka.integrations.fastapi import FromDishka, inject

from application.tasks.dto import TaskCreateDTO
from application.tasks.service import TaskService
from domain.tasks.enums import TaskPriority, TaskStatus
from domain.tasks.exceptions import InvalidTaskStateError
from domain.tasks.interfaces import Pagination, TaskFilter
from app.api.schemas.task import (
    TaskCreateRequest,
    TaskListResponse,
    TaskResponse,
    TaskStatusResponse,
)

router = APIRouter(prefix="/tasks", tags=["tasks"])


def _build_filter(
    status: Optional[TaskStatus],
    priority: Optional[TaskPriority],
    created_from: Optional[datetime],
    created_to: Optional[datetime],
    search: Optional[str],
) -> TaskFilter:
    return TaskFilter(
        status=status,
        priority=priority,
        created_from=created_from,
        created_to=created_to,
        search=search,
    )


@router.post("", response_model=TaskResponse, status_code=status.HTTP_201_CREATED)
@inject
async def create_task(
    payload: TaskCreateRequest,
    service: FromDishka[TaskService],
) -> TaskResponse:
    """Создает новую задачу и возвращает её представление."""
    dto = await service.create_task(
        TaskCreateDTO(
            title=payload.title,
            description=payload.description,
            priority=payload.priority,
        )
    )
    return TaskResponse.model_validate(dto)


@router.get("", response_model=TaskListResponse)
@inject
async def list_tasks(
    service: FromDishka[TaskService],
    status_filter: Optional[TaskStatus] = Query(None, alias="status"),
    priority_filter: Optional[TaskPriority] = Query(None, alias="priority"),
    search: Optional[str] = Query(None, min_length=1, max_length=255),
    created_from: Optional[datetime] = Query(None),
    created_to: Optional[datetime] = Query(None),
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
) -> TaskListResponse:
    filters = _build_filter(status_filter, priority_filter, created_from, created_to, search)
    pagination = Pagination(limit=limit, offset=offset)
    result = await service.list_tasks(filters=filters, pagination=pagination)
    return TaskListResponse(
        items=[TaskResponse.model_validate(item) for item in result.items],
        total=result.total,
        limit=limit,
        offset=offset,
    )


@router.get("/{task_id}", response_model=TaskResponse)
@inject
async def get_task(task_id: str, service: FromDishka[TaskService]) -> TaskResponse:
    """Возвращает подробную информацию по задаче."""
    dto = await service.get_task(task_id)
    if not dto:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Task not found")
    return TaskResponse.model_validate(dto)


@router.get("/{task_id}/status", response_model=TaskStatusResponse)
@inject
async def get_task_status(task_id: str, service: FromDishka[TaskService]) -> TaskStatusResponse:
    """Возвращает только статус задачи по идентификатору."""
    dto = await service.get_task(task_id)
    if not dto:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Task not found")
    return TaskStatusResponse(id=dto.id, status=dto.status)


@router.delete(
    "/{task_id}",
    response_model=TaskResponse,
    status_code=status.HTTP_200_OK,
)
@inject
async def cancel_task(task_id: str, service: FromDishka[TaskService]) -> TaskResponse:
    """Отменяет задачу и возвращает её актуальное состояние."""
    try:
        dto = await service.cancel_task(task_id)
    except InvalidTaskStateError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc
    if not dto:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Task not found")
    return TaskResponse.model_validate(dto)

