from __future__ import annotations

from typing import Optional, Sequence

from sqlalchemy import Select, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from domain.tasks.entities import Task
from domain.tasks.enums import TaskPriority, TaskStatus
from domain.tasks.interfaces import Pagination, TaskFilter, TaskRepository
from infrastructure.db.models.task import TaskModel


class SqlAlchemyTaskRepository(TaskRepository):
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def add(self, task: Task) -> None:
        self._session.add(self._to_model(task))

    async def get(self, task_id: str) -> Optional[Task]:
        stmt = select(TaskModel).where(TaskModel.id == task_id)
        result = await self._session.execute(stmt)
        model = result.scalar_one_or_none()
        return self._to_entity(model) if model else None

    async def list(self, filters: TaskFilter, pagination: Pagination) -> tuple[Sequence[Task], int]:
        stmt = select(TaskModel)
        stmt = self._apply_filters(stmt, filters)
        stmt = stmt.order_by(TaskModel.priority.desc(), TaskModel.created_at.asc())
        count_stmt = stmt.with_only_columns(func.count()).order_by(None)

        stmt = stmt.limit(pagination.limit).offset(pagination.offset)

        result = await self._session.execute(stmt)
        items = [self._to_entity(model) for model in result.scalars().all()]

        total_result = await self._session.execute(count_stmt)
        total = total_result.scalar_one()

        return items, int(total)

    async def delete(self, task_id: str) -> None:
        stmt = select(TaskModel).where(TaskModel.id == task_id)
        result = await self._session.execute(stmt)
        model = result.scalar_one_or_none()
        if model:
            await self._session.delete(model)

    async def lock_next_task(self) -> Optional[Task]:
        stmt = (
            select(TaskModel)
            .where(TaskModel.status.in_([TaskStatus.PENDING, TaskStatus.NEW]))
            .order_by(TaskModel.priority.desc(), TaskModel.created_at.asc())
            .with_for_update(skip_locked=True)
            .limit(1)
        )
        result = await self._session.execute(stmt)
        model = result.scalar_one_or_none()
        if not model:
            return None
        task = self._to_entity(model)
        task.locked = True
        return task

    async def save(self, task: Task) -> None:
        existing = await self._session.get(TaskModel, task.id, with_for_update=False)
        if not existing:
            self._session.add(self._to_model(task))
            return
        existing.title = task.title
        existing.description = task.description
        existing.priority = task.priority
        existing.status = task.status
        existing.created_at = task.created_at
        existing.started_at = task.started_at
        existing.finished_at = task.finished_at
        existing.result = task.result
        existing.error = task.error

    def _apply_filters(self, stmt: Select, filters: TaskFilter) -> Select:
        if filters.status:
            stmt = stmt.where(TaskModel.status == filters.status)
        if filters.priority:
            stmt = stmt.where(TaskModel.priority == filters.priority)
        if filters.created_from:
            stmt = stmt.where(TaskModel.created_at >= filters.created_from)
        if filters.created_to:
            stmt = stmt.where(TaskModel.created_at <= filters.created_to)
        if filters.search:
            pattern = f"%{filters.search.lower()}%"
            stmt = stmt.where(
                func.lower(TaskModel.title).like(pattern)
                | func.lower(TaskModel.description).like(pattern)
            )
        return stmt

    def _to_model(self, task: Task) -> TaskModel:
        return TaskModel(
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

    def _to_entity(self, model: TaskModel) -> Task:
        return Task(
            id=model.id,
            title=model.title,
            description=model.description,
            priority=TaskPriority(model.priority),
            status=TaskStatus(model.status),
            created_at=model.created_at,
            started_at=model.started_at,
            finished_at=model.finished_at,
            result=model.result,
            error=model.error,
        )

