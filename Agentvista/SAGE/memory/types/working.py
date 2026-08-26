"""实现容量有限、自动过期的工作记忆。"""

from __future__ import annotations

import re
from datetime import datetime, timedelta
from typing import Any

from SAGE.memory.base import BaseMemory, MemoryItem


_TERM_PATTERN = re.compile(r"[a-z0-9_]+|[\u4e00-\u9fff]")


class WorkingMemory(BaseMemory):
    """保存一个用户在当前运行期间使用的临时记忆。"""

    def __init__(
        self,
        user_id: str,
        max_capacity: int = 50,
        ttl_minutes: int = 60,
    ) -> None:
        user_id = user_id.strip()
        if not user_id:
            raise ValueError("working memory user_id cannot be empty.")
        if (
            isinstance(max_capacity, bool)
            or not isinstance(max_capacity, int)
            or max_capacity < 1
        ):
            raise ValueError("working memory capacity must be positive.")
        if (
            isinstance(ttl_minutes, bool)
            or not isinstance(ttl_minutes, int)
            or ttl_minutes < 1
        ):
            raise ValueError("working memory TTL must be positive.")

        self.user_id = user_id
        self.max_capacity = max_capacity
        self.ttl_minutes = ttl_minutes
        self._memories: list[MemoryItem] = []

    def add(self, memory: MemoryItem) -> str:
        """添加工作记忆，容量已满时淘汰最低优先级记忆。"""

        self._expire()
        if memory.memory_type != "working":
            raise ValueError("working memory only accepts type 'working'.")
        if memory.user_id != self.user_id:
            raise ValueError("memory user_id does not match working memory.")
        if any(item.id == memory.id for item in self._memories):
            raise ValueError(f"memory id already exists: {memory.id!r}.")
        if len(self._memories) >= self.max_capacity:
            lowest = min(
                self._memories,
                key=lambda item: (item.importance, item.created_at),
            )
            self._memories.remove(lowest)

        self._memories.append(memory)
        return memory.id

    def retrieve(
        self,
        query: str,
        limit: int = 5,
        **filters: Any,
    ) -> list[MemoryItem]:
        """使用关键词相关度检索当前用户的工作记忆。"""

        if not isinstance(query, str) or not query.strip():
            raise ValueError("working memory query cannot be empty.")
        if isinstance(limit, bool) or not isinstance(limit, int) or limit < 1:
            raise ValueError("working memory limit must be a positive integer.")

        allowed_filters = {"session_id", "min_importance"}
        unknown_filters = set(filters) - allowed_filters
        if unknown_filters:
            names = ", ".join(sorted(unknown_filters))
            raise ValueError(f"unsupported working memory filters: {names}.")

        session_id = filters.get("session_id")
        min_importance = filters.get("min_importance", 0.0)
        if session_id is not None and (
            not isinstance(session_id, str) or not session_id.strip()
        ):
            raise ValueError("working memory session_id cannot be empty.")
        if (
            isinstance(min_importance, bool)
            or not isinstance(min_importance, (int, float))
            or not 0 <= min_importance <= 1
        ):
            raise ValueError("min_importance must be between 0 and 1.")

        self._expire()
        scored: list[tuple[float, MemoryItem]] = []
        for memory in self._memories:
            if session_id is not None and memory.session_id != session_id.strip():
                continue
            if memory.importance < min_importance:
                continue
            score = self._keyword_score(query, memory.content)
            if score > 0:
                scored.append((score, memory))

        scored.sort(
            key=lambda item: (
                item[0],
                item[1].importance,
                item[1].updated_at,
            ),
            reverse=True,
        )
        return [memory for _, memory in scored[:limit]]

    def list_memories(
        self,
        limit: int | None = None,
    ) -> list[MemoryItem]:
        """按照更新时间列出仍在有效期内的工作记忆。"""

        if limit is not None and (
            isinstance(limit, bool)
            or not isinstance(limit, int)
            or limit < 1
        ):
            raise ValueError("working memory limit must be positive.")

        self._expire()
        memories = sorted(
            self._memories,
            key=lambda memory: memory.updated_at,
            reverse=True,
        )
        return memories if limit is None else memories[:limit]

    def count(self) -> int:
        """返回仍在有效期内的工作记忆数量。"""

        self._expire()
        return len(self._memories)

    def update(
        self,
        memory_id: str,
        content: str | None = None,
        importance: float | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> bool:
        """更新仍在有效期内的工作记忆。"""

        self._expire()
        if content is None and importance is None and metadata is None:
            return False

        for index, memory in enumerate(self._memories):
            if memory.id != memory_id:
                continue
            values = memory.to_dict()
            if content is not None:
                values["content"] = content
            if importance is not None:
                values["importance"] = importance
            if metadata is not None:
                values["metadata"] = metadata
            values["updated_at"] = datetime.now()
            self._memories[index] = MemoryItem.from_dict(values)
            return True
        return False

    def remove(self, memory_id: str) -> bool:
        """删除仍在有效期内的指定工作记忆。"""

        self._expire()
        for memory in self._memories:
            if memory.id == memory_id:
                self._memories.remove(memory)
                return True
        return False

    def clear(self) -> int:
        """清空工作记忆并返回删除数量。"""

        count = len(self._memories)
        self._memories.clear()
        return count

    def _expire(self) -> None:
        """删除超过 TTL 的记忆。"""

        cutoff = datetime.now() - timedelta(minutes=self.ttl_minutes)
        self._memories = [
            memory
            for memory in self._memories
            if memory.created_at >= cutoff
        ]

    @staticmethod
    def _keyword_score(query: str, content: str) -> float:
        """计算同时适用于中英文的简单关键词重合度。"""

        normalized_query = query.strip().casefold()
        normalized_content = content.casefold()
        if normalized_query in normalized_content:
            return 1.0

        query_terms = set(_TERM_PATTERN.findall(normalized_query))
        if not query_terms:
            return 0.0
        content_terms = set(_TERM_PATTERN.findall(normalized_content))
        return len(query_terms & content_terms) / len(query_terms)
