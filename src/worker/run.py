from __future__ import annotations

import asyncio
import json
from typing import Any

import aio_pika
import structlog
from aio_pika import IncomingMessage

from domain.tasks.enums import TaskStatus
from domain.tasks.exceptions import InvalidTaskStateError
from infrastructure.config.settings import get_settings
from infrastructure.db.session import create_session_factory
from infrastructure.db.uow import SqlAlchemyUnitOfWork

logger = structlog.get_logger(__name__)


async def process_task(task_id: str, session_factory, settings) -> None:
    """Обрабатывает задачу: переводит в работу, выполняет и завершает."""
    uow = SqlAlchemyUnitOfWork(session_factory)
    async with uow as uow_ctx:
        repository = uow_ctx.task_repository
        if repository is None:
            raise RuntimeError("Task repository is not initialized in worker")
        task = await repository.get(task_id)
        if task is None:
            logger.warning("worker.task.not_found", task_id=task_id)
            return
        if task.status in {TaskStatus.CANCELLED, TaskStatus.COMPLETED, TaskStatus.FAILED}:
            logger.info("worker.task.skip", task_id=task_id, status=task.status)
            return

        try:
            task.mark_in_progress()
            await repository.save(task)
            await uow_ctx.commit()
        except InvalidTaskStateError as err:
            logger.warning("worker.task.invalid_state", task_id=task_id, error=str(err))
            return

    await asyncio.sleep(settings.task_processing_delay_seconds)

    uow = SqlAlchemyUnitOfWork(session_factory)
    async with uow as uow_ctx:
        repository = uow_ctx.task_repository
        if repository is None:
            raise RuntimeError("Task repository is not initialized in worker")
        task = await repository.get(task_id)
        if task is None:
            logger.warning("worker.task.not_found_after_start", task_id=task_id)
            return
        if task.status == TaskStatus.CANCELLED:
            logger.info("worker.task.cancelled_during_processing", task_id=task_id)
            return
        if task.status != TaskStatus.IN_PROGRESS:
            logger.warning("worker.task.invalid_completion_state", task_id=task_id, status=task.status)
            return
        try:
            task.mark_completed(result="Processed successfully")
        except InvalidTaskStateError as err:
            logger.warning("worker.task.invalid_completion_state", task_id=task_id, status=task.status, error=str(err))
            return
        await repository.save(task)
        await uow_ctx.commit()
    logger.info("worker.task.completed", task_id=task_id)


async def handle_message(message: IncomingMessage, session_factory, settings) -> None:
    """Разбирает сообщение очереди и запускает обработку задачи."""
    async with message.process(requeue=False):
        payload = json.loads(message.body.decode("utf-8"))
        task_id = payload.get("task_id")
        if not task_id:
            logger.error("worker.invalid_message", payload=payload)
            return
        try:
            await process_task(task_id, session_factory, settings)
        except Exception as exc:  # noqa: BLE001
            uow = SqlAlchemyUnitOfWork(session_factory)
            async with uow as uow_ctx:
                repository = uow_ctx.task_repository
                if repository is None:
                    raise RuntimeError("Task repository is not initialized in worker")
                task = await repository.get(task_id)
                if task:
                    try:
                        task.mark_failed(error=str(exc))
                        await repository.save(task)
                        await uow_ctx.commit()
                    except InvalidTaskStateError:
                        logger.warning(
                            "worker.task.fail_update_skipped",
                            task_id=task_id,
                            status=task.status,
                        )
            logger.exception("worker.task.failed", task_id=task_id, error=str(exc))


async def main() -> None:
    """Точка входа воркера: подключение к RabbitMQ и цикл обработки."""
    settings = get_settings()
    session_factory = create_session_factory(settings)

    connection = await aio_pika.connect_robust(settings.rabbitmq_url)
    channel = await connection.channel()
    await channel.set_qos(prefetch_count=settings.worker_prefetch_count)
    queue = await channel.declare_queue(settings.rabbitmq_task_queue, durable=True)

    logger.info("worker.started", queue=queue.name)

    async with queue.iterator() as queue_iter:
        async for message in queue_iter:
            await handle_message(message, session_factory, settings)


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        logger.info("worker.shutdown")

