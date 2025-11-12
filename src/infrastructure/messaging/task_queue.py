from __future__ import annotations

import json
from typing import Optional

import aio_pika
from aio_pika import RobustChannel, RobustConnection

from domain.tasks.entities import Task
from domain.tasks.interfaces import TaskQueue
from infrastructure.config.settings import AppSettings


class RabbitMQTaskQueue(TaskQueue):
    def __init__(self, settings: AppSettings) -> None:
        self._url = settings.rabbitmq_url
        self._queue_name = settings.rabbitmq_task_queue
        self._connection: Optional[RobustConnection] = None
        self._channel: Optional[RobustChannel] = None

    async def _get_channel(self) -> RobustChannel:
        if self._connection is None or self._connection.is_closed:
            self._connection = await aio_pika.connect_robust(self._url)
            self._channel = await self._connection.channel()
            await self._channel.set_qos(prefetch_count=1)
            await self._channel.declare_queue(self._queue_name, durable=True)
        elif self._channel is None or self._channel.is_closed:
            self._channel = await self._connection.channel()
            await self._channel.set_qos(prefetch_count=1)
        return self._channel

    async def publish(self, task: Task) -> None:
        channel = await self._get_channel()
        message = aio_pika.Message(
            body=json.dumps({"task_id": task.id}).encode("utf-8"),
            delivery_mode=aio_pika.DeliveryMode.PERSISTENT,
        )
        await channel.default_exchange.publish(message, routing_key=self._queue_name)

    async def requeue(self, task: Task) -> None:
        await self.publish(task)

    async def ack(self, task_id: str, delivery_tag: Optional[int] = None) -> None:  # pragma: no cover
        # Acknowledgement handled by consumer; producer interface no-op.
        return None

    async def close(self) -> None:
        if self._channel and not self._channel.is_closed:
            await self._channel.close()
        if self._connection and not self._connection.is_closed:
            await self._connection.close()

