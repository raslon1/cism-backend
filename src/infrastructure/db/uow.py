from __future__ import annotations

from typing import Optional

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from domain.tasks.interfaces import UnitOfWork
from infrastructure.db.repositories.task_repository import SqlAlchemyTaskRepository


class SqlAlchemyUnitOfWork(UnitOfWork):
    def __init__(self, session_factory: async_sessionmaker[AsyncSession]) -> None:
        self._session_factory = session_factory
        self._session: Optional[AsyncSession] = None
        self.task_repository: Optional[SqlAlchemyTaskRepository] = None

    async def __aenter__(self) -> "SqlAlchemyUnitOfWork":
        self._session = self._session_factory()
        self.task_repository = SqlAlchemyTaskRepository(self._session)
        return self

    async def __aexit__(self, exc_type, exc, tb) -> None:
        if exc:
            await self._session.rollback()
        else:
            await self._session.commit()
        await self._session.close()
        self._session = None
        self.task_repository = None

    async def commit(self) -> None:
        if not self._session:
            raise RuntimeError("UnitOfWork not started")
        await self._session.commit()

    async def rollback(self) -> None:
        if not self._session:
            return
        await self._session.rollback()

