"""定义记忆系统共用的数据结构和接口。"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Literal
from uuid import uuid4


MemoryType = Literal[
    "working",
    "episodic",
    "semantic",
    "perceptual",
]


@dataclass
class MemoryItem:
    """保存一条标准化记忆。"""

    content: str
    memory_type: MemoryType = "working"
    importance: float = 0.5
    user_id: str = "default_user"
    session_id: str | None = None
    metadata: dict[str, Any] = field(default_factory=dict)
    id: str = field(default_factory=lambda: uuid4().hex)
    created_at: datetime = field(default_factory=datetime.now)
    updated_at: datetime = field(default_factory=datetime.now)

    def __post_init__(self) -> None:
        """检查并规范化记忆的基础字段。"""

        if not isinstance(self.content, str) or not self.content.strip():
            raise ValueError("memory content cannot be empty.")
        if self.memory_type not in (
            "working",
            "episodic",
            "semantic",
            "perceptual",
        ):
            raise ValueError(f"unsupported memory type: {self.memory_type!r}.")
        if isinstance(self.importance, bool) or not isinstance(
            self.importance,
            (int, float),
        ):
            raise TypeError("memory importance must be a number.")
        if not 0 <= self.importance <= 1:
            raise ValueError("memory importance must be between 0 and 1.")
        if not isinstance(self.user_id, str) or not self.user_id.strip():
            raise ValueError("memory user_id cannot be empty.")
        if self.session_id is not None and (
            not isinstance(self.session_id, str)
            or not self.session_id.strip()
        ):
            raise ValueError("memory session_id cannot be empty when provided.")
        if not isinstance(self.metadata, dict):
            raise TypeError("memory metadata must be a dictionary.")

        self.content = self.content.strip()
        self.importance = float(self.importance)
        self.user_id = self.user_id.strip()
        if self.session_id is not None:
            self.session_id = self.session_id.strip()
        self.metadata = dict(self.metadata)

    def to_dict(self) -> dict[str, Any]:
        """转换成适合存储和工具返回的字典。"""

        return {
            "id": self.id,
            "content": self.content,
            "memory_type": self.memory_type,
            "importance": self.importance,
            "user_id": self.user_id,
            "session_id": self.session_id,
            "metadata": dict(self.metadata),
            "created_at": self.created_at.isoformat(),
            "updated_at": self.updated_at.isoformat(),
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> MemoryItem:
        """从存储层返回的字典恢复一条记忆。"""

        values = dict(data)
        for field_name in ("created_at", "updated_at"):
            value = values.get(field_name)
            if isinstance(value, str):
                values[field_name] = datetime.fromisoformat(value)
        return cls(**values)


class BaseMemory(ABC):
    """规定四种记忆共同支持的操作。"""

    @abstractmethod
    def add(self, memory: MemoryItem) -> str:
        """添加记忆并返回记忆ID。"""

    @abstractmethod
    def retrieve(
        self,
        query: str,
        limit: int = 5,
        **filters: Any,
    ) -> list[MemoryItem]:
        """检索与查询相关的记忆。"""

    @abstractmethod
    def list_memories(
        self,
        limit: int | None = None,
    ) -> list[MemoryItem]:
        """按照更新时间列出记忆。"""

    @abstractmethod
    def count(self) -> int:
        """返回当前记忆数量。"""

    @abstractmethod
    def update(
        self,
        memory_id: str,
        content: str | None = None,
        importance: float | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> bool:
        """更新指定记忆。"""

    @abstractmethod
    def remove(self, memory_id: str) -> bool:
        """删除指定记忆。"""

    @abstractmethod
    def clear(self) -> int:
        """清空记忆并返回删除数量。"""
