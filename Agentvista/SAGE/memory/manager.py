"""统一协调四种记忆的高级操作。"""

from __future__ import annotations

from collections.abc import Mapping
from datetime import datetime, timedelta
from math import ceil
from typing import Any, Literal

from SAGE.memory.base import BaseMemory, MemoryItem, MemoryType


ForgetStrategy = Literal[
    "importance_based",
    "time_based",
    "capacity_based",
]

_MEMORY_TYPES: tuple[MemoryType, ...] = (
    "working",
    "episodic",
    "semantic",
    "perceptual",
)


class MemoryManager:
    """把统一操作分发给已经创建好的记忆模块。"""

    def __init__(
        self,
        user_id: str,
        memories: Mapping[MemoryType, BaseMemory],
        session_id: str | None = None,
    ) -> None:
        if not isinstance(user_id, str) or not user_id.strip():
            raise ValueError("memory manager user_id cannot be empty.")
        if session_id is not None and (
            not isinstance(session_id, str) or not session_id.strip()
        ):
            raise ValueError("memory manager session_id cannot be empty.")
        if not memories:
            raise ValueError("memory manager requires at least one memory type.")

        unknown_types = set(memories) - set(_MEMORY_TYPES)
        if unknown_types:
            names = ", ".join(sorted(unknown_types))
            raise ValueError(f"unsupported memory types: {names}.")

        self.user_id = user_id.strip()
        self.session_id = session_id.strip() if session_id is not None else None
        self.memories: dict[MemoryType, BaseMemory] = {}
        for memory_type in _MEMORY_TYPES:
            memory = memories.get(memory_type)
            if memory is None:
                continue
            if not isinstance(memory, BaseMemory):
                raise TypeError(f"{memory_type} must implement BaseMemory.")
            if getattr(memory, "user_id", None) != self.user_id:
                raise ValueError(
                    f"{memory_type} user_id does not match memory manager."
                )
            self.memories[memory_type] = memory

    def add_memory(
        self,
        content: str,
        memory_type: MemoryType = "working",
        importance: float = 0.5,
        metadata: dict[str, Any] | None = None,
    ) -> str:
        """添加一条指定类型的记忆。"""

        memory = self._get_memory(memory_type)
        item = MemoryItem(
            content=content,
            memory_type=memory_type,
            importance=importance,
            user_id=self.user_id,
            session_id=self.session_id,
            metadata=metadata if metadata is not None else {},
        )
        return memory.add(item)

    def retrieve_memories(
        self,
        query: str,
        memory_types: list[MemoryType] | None = None,
        limit: int = 5,
        min_importance: float = 0.1,
    ) -> list[MemoryItem]:
        """检索指定类型，并交错合并各类型的排序结果。"""

        selected_types = self._select_types(memory_types)
        groups = [
            self.memories[memory_type].retrieve(
                query,
                limit=limit,
                min_importance=min_importance,
            )
            for memory_type in selected_types
        ]
        return self._merge_ranked_results(groups, limit)

    def get_summary(
        self,
        memory_types: list[MemoryType] | None = None,
        limit: int = 10,
    ) -> dict[str, Any]:
        """返回最近记忆的结构化概览。"""

        selected_types = self._select_types(memory_types)
        groups = [
            self.memories[memory_type].list_memories(limit=limit)
            for memory_type in selected_types
        ]
        items = self._merge_ranked_results(groups, limit)
        counts = {
            memory_type: self.memories[memory_type].count()
            for memory_type in selected_types
        }
        return {
            "total": sum(counts.values()),
            "by_type": counts,
            "items": [item.to_dict() for item in items],
        }

    def get_stats(self) -> dict[str, Any]:
        """统计全部已启用记忆的数量。"""

        counts = {
            memory_type: memory.count()
            for memory_type, memory in self.memories.items()
        }
        return {
            "total": sum(counts.values()),
            "by_type": counts,
        }

    def update_memory(
        self,
        memory_id: str,
        content: str | None = None,
        importance: float | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> bool:
        """在已启用的记忆模块中定位并更新记忆。"""

        for memory in self.memories.values():
            if memory.update(
                memory_id,
                content=content,
                importance=importance,
                metadata=metadata,
            ):
                return True
        return False

    def remove_memory(self, memory_id: str) -> bool:
        """在已启用的记忆模块中定位并删除记忆。"""

        for memory in self.memories.values():
            if memory.remove(memory_id):
                return True
        return False

    def forget_memories(
        self,
        strategy: ForgetStrategy = "importance_based",
        threshold: float = 0.1,
        max_age_days: int = 30,
    ) -> int:
        """按照重要性、时间或删除比例遗忘记忆。"""

        if strategy not in (
            "importance_based",
            "time_based",
            "capacity_based",
        ):
            raise ValueError(f"unsupported forget strategy: {strategy!r}.")
        if (
            isinstance(threshold, bool)
            or not isinstance(threshold, (int, float))
            or not 0 <= threshold <= 1
        ):
            raise ValueError("forget threshold must be between 0 and 1.")
        if (
            isinstance(max_age_days, bool)
            or not isinstance(max_age_days, int)
            or max_age_days < 1
        ):
            raise ValueError("max_age_days must be a positive integer.")

        indexed_items = [
            (memory, item)
            for memory in self.memories.values()
            for item in memory.list_memories()
        ]
        if strategy == "importance_based":
            candidates = [
                pair
                for pair in indexed_items
                if pair[1].importance < threshold
            ]
        elif strategy == "time_based":
            candidates = []
            for pair in indexed_items:
                item = pair[1]
                now = datetime.now(item.updated_at.tzinfo)
                if item.updated_at < now - timedelta(days=max_age_days):
                    candidates.append(pair)
        else:
            delete_count = (
                ceil(len(indexed_items) * threshold)
                if threshold > 0
                else 0
            )
            candidates = sorted(
                indexed_items,
                key=lambda pair: (
                    pair[1].importance,
                    pair[1].updated_at,
                ),
            )[:delete_count]

        return sum(
            1
            for memory, item in candidates
            if memory.remove(item.id)
        )

    def consolidate_memories(
        self,
        from_type: MemoryType = "working",
        to_type: MemoryType = "episodic",
        importance_threshold: float = 0.7,
    ) -> int:
        """把符合重要性要求的记忆移动到目标类型。"""

        if from_type == to_type:
            raise ValueError("source and target memory types must differ.")
        if (
            isinstance(importance_threshold, bool)
            or not isinstance(importance_threshold, (int, float))
            or not 0 <= importance_threshold <= 1
        ):
            raise ValueError("importance threshold must be between 0 and 1.")

        source = self._get_memory(from_type)
        target = self._get_memory(to_type)
        candidates = [
            item
            for item in source.list_memories()
            if item.importance >= importance_threshold
        ]

        consolidated = 0
        for item in candidates:
            metadata = dict(item.metadata)
            metadata["consolidated_from_memory_id"] = item.id
            metadata["consolidated_from_type"] = item.memory_type
            target_item = MemoryItem(
                content=item.content,
                memory_type=to_type,
                importance=item.importance,
                user_id=self.user_id,
                session_id=item.session_id,
                metadata=metadata,
            )
            target_id = target.add(target_item)
            try:
                removed = source.remove(item.id)
            except Exception:
                target.remove(target_id)
                raise
            if not removed:
                target.remove(target_id)
                raise RuntimeError(
                    f"failed to remove consolidated memory: {item.id!r}."
                )
            consolidated += 1
        return consolidated

    def clear_all(self) -> int:
        """清空全部已启用的记忆模块。"""

        return sum(memory.clear() for memory in self.memories.values())

    def _get_memory(self, memory_type: MemoryType) -> BaseMemory:
        """取得已启用的指定记忆模块。"""

        memory = self.memories.get(memory_type)
        if memory is None:
            raise ValueError(f"memory type is not enabled: {memory_type!r}.")
        return memory

    def _select_types(
        self,
        memory_types: list[MemoryType] | None,
    ) -> list[MemoryType]:
        """校验并去重需要操作的记忆类型。"""

        if memory_types is None:
            return list(self.memories)
        selected: list[MemoryType] = []
        for memory_type in memory_types:
            self._get_memory(memory_type)
            if memory_type not in selected:
                selected.append(memory_type)
        if not selected:
            raise ValueError("at least one memory type must be selected.")
        return selected

    @staticmethod
    def _merge_ranked_results(
        groups: list[list[MemoryItem]],
        limit: int,
    ) -> list[MemoryItem]:
        """交错合并结果，并保留每个记忆模块内部的排序。"""

        if isinstance(limit, bool) or not isinstance(limit, int) or limit < 1:
            raise ValueError("memory limit must be a positive integer.")

        merged: list[MemoryItem] = []
        seen_ids: set[str] = set()
        index = 0
        while len(merged) < limit:
            added = False
            for group in groups:
                if index >= len(group):
                    continue
                item = group[index]
                added = True
                if item.id not in seen_ids:
                    merged.append(item)
                    seen_ids.add(item.id)
                    if len(merged) == limit:
                        break
            if not added:
                break
            index += 1
        return merged
