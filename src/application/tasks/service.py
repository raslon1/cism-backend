from __future__ import annotations

import uuid
from datetime import UTC, datetime
from typing import Optional

import structlog

"""Сервис прикладного уровня для управления жизненным циклом задач."""

from application.tasks.dto import TaskCreateDTO, TaskDTO, TaskListResult
from domain.tasks.entities import Task
from domain.tasks.enums import TaskPriority, TaskStatus
from domain.tasks.exceptions import InvalidTaskStateError
from domain.tasks.interfaces import Pagination, TaskFilter, TaskQueue, UnitOfWork

logger = structlog.get_logger(__name__)


class TaskService:
    """Инкапсулирует бизнес-логику создания, получения и отмены задач."""

    def __init__(self, uow: UnitOfWork, queue: TaskQueue) -> None:
        """Инициализирует сервис с единицей работы и очередью сообщений."""
        self._uow = uow
        self._queue = queue

    async def create_task(self, data: TaskCreateDTO) -> TaskDTO:
        """Создает новую задачу и публикует её идентификатор в очередь."""
        task = Task(
            id=str(uuid.uuid4()),
            title=data.title,
            description=data.description,
            priority=data.priority,
            status=TaskStatus.NEW,
            created_at=datetime.now(UTC),
        )
        task.mark_pending()

        async with self._uow as uow:
            repository = uow.task_repository
            if repository is None:
                raise RuntimeError("Task repository is not initialized")
            await repository.add(task)
            await uow.commit()

        await self._queue.publish(task)
        logger.info("task.created", task_id=task.id)
        return self._to_dto(task)

    async def get_task(self, task_id: str) -> Optional[TaskDTO]:
        """Возвращает задачу по идентификатору или None, если она не найдена."""
        async with self._uow as uow:
            repository = uow.task_repository
            if repository is None:
                raise RuntimeError("Task repository is not initialized")
            task = await repository.get(task_id)
        return self._to_dto(task) if task else None

    async def list_tasks(
        self,
        filters: TaskFilter,
        pagination: Pagination,
    ) -> TaskListResult:
        """Возвращает список задач с учетом фильтров и пагинации."""
        async with self._uow as uow:
            repository = uow.task_repository
            if repository is None:
                raise RuntimeError("Task repository is not initialized")
            tasks, total = await repository.list(filters, pagination)
        items = [self._to_dto(task) for task in tasks]
        return TaskListResult(items=items, total=total)

    async def cancel_task(self, task_id: str) -> Optional[TaskDTO]:
        """Отменяет задачу, если она еще не завершена, и возвращает её состояние."""
        async with self._uow as uow:
            repository = uow.task_repository
            if repository is None:
                raise RuntimeError("Task repository is not initialized")
            task = await repository.get(task_id)
            if not task:
                return None
            try:
                task.cancel()
            except InvalidTaskStateError:
                await uow.rollback()
                raise
            await repository.save(task)
            await uow.commit()
        logger.info("task.cancelled", task_id=task_id)
        return self._to_dto(task)

    def _to_dto(self, task: Task) -> TaskDTO:
        """Преобразует доменную сущность задачи в DTO для выдачи наружу."""
        return TaskDTO(
            id=task.id,
            title=task.title,
            description=task.description,
            priority=task.priority,
            status=task.status,
            created_at=task.created_at,
            started_at=task.started_at,
            finished_at=task.finished_at,
            result=task.result,
            error=task.error,
        )

