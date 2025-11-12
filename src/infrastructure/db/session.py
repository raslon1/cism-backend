from __future__ import annotations

from typing import AsyncGenerator, Callable

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from infrastructure.config.settings import AppSettings


def create_engine(settings: AppSettings):
    return create_async_engine(settings.database_dsn, echo=settings.app_env == "development")


def create_session_factory(settings: AppSettings) -> async_sessionmaker[AsyncSession]:
    engine = create_engine(settings)
    return async_sessionmaker(engine, expire_on_commit=False)


async def get_session(session_factory: async_sessionmaker[AsyncSession]) -> AsyncGenerator[AsyncSession, None]:
    async with session_factory() as session:
        yield session

