from __future__ import annotations

from enum import Enum


class TaskStatus(str, Enum):
    NEW = "NEW"
    PENDING = "PENDING"
    IN_PROGRESS = "IN_PROGRESS"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"
    CANCELLED = "CANCELLED"


class TaskPriority(int, Enum):
    LOW = 1
    MEDIUM = 2
    HIGH = 3

    @classmethod
    def from_str(cls, value: str) -> "TaskPriority":
        """Преобразует строковое значение приоритета в перечисление."""
        mapping = {
            "LOW": cls.LOW,
            "MEDIUM": cls.MEDIUM,
            "HIGH": cls.HIGH,
        }
        try:
            return mapping[value.upper()]
        except KeyError as exc:
            raise ValueError(f"Unknown priority: {value}") from exc

