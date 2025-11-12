from datetime import datetime, timedelta

import pytest

from domain.tasks.entities import Task
from domain.tasks.enums import TaskPriority, TaskStatus
from domain.tasks.exceptions import InvalidTaskStateError


def make_task(status: TaskStatus = TaskStatus.NEW) -> Task:
    return Task(
        id="task-1",
        title="Test",
        description=None,
        priority=TaskPriority.MEDIUM,
        status=status,
        created_at=datetime.utcnow(),
    )


def test_mark_pending_from_new():
    task = make_task()
    task.mark_pending()
    assert task.status == TaskStatus.PENDING


def test_mark_in_progress_sets_start_time():
    task = make_task(TaskStatus.PENDING)
    task.mark_in_progress()
    assert task.status == TaskStatus.IN_PROGRESS
    assert task.started_at is not None


def test_mark_completed_requires_in_progress():
    task = make_task(TaskStatus.IN_PROGRESS)
    task.started_at = datetime.utcnow() - timedelta(minutes=1)
    task.mark_completed(result="done")
    assert task.status == TaskStatus.COMPLETED
    assert task.finished_at is not None
    assert task.result == "done"


def test_mark_failed_sets_error():
    task = make_task(TaskStatus.IN_PROGRESS)
    task.mark_failed("boom")
    assert task.status == TaskStatus.FAILED
    assert task.error == "boom"
    assert task.finished_at is not None


def test_cancel_from_pending():
    task = make_task(TaskStatus.PENDING)
    task.cancel()
    assert task.status == TaskStatus.CANCELLED


def test_cancel_completed_raises():
    task = make_task(TaskStatus.COMPLETED)
    with pytest.raises(InvalidTaskStateError):
        task.cancel()

