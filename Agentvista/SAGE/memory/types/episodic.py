"""实现持久化的情景记忆。"""

from __future__ import annotations

from datetime import datetime
from typing import Any

from SAGE.memory.base import BaseMemory, MemoryItem
from SAGE.memory.embedding import EmbeddingClient
from SAGE.memory.storage.document_store import SQLiteDocumentStore
from SAGE.memory.storage.qdrant_store import QdrantVectorStore


class EpisodicMemory(BaseMemory):
    """保存一个用户的具体事件和智能体经历。"""

    def __init__(
        self,
        user_id: str,
        document_store: SQLiteDocumentStore,
        vector_store: QdrantVectorStore,
        embedder: EmbeddingClient,
    ) -> None:
        if not isinstance(user_id, str) or not user_id.strip():
            raise ValueError("episodic memory user_id cannot be empty.")

        self.user_id = user_id.strip()
        self.document_store = document_store
        self.vector_store = vector_store
        self.embedder = embedder

    def add(self, memory: MemoryItem) -> str:
        """同时保存情景记忆的完整内容和文本向量。"""

        if memory.memory_type != "episodic":
            raise ValueError("episodic memory only accepts type 'episodic'.")
        if memory.user_id != self.user_id:
            raise ValueError("memory user_id does not match episodic memory.")
        vector = self.embedder.embed_one(memory.content)
        self.document_store.add(memory)
        try:
            self.vector_store.add(memory, vector)
        except Exception:
            self.document_store.remove(memory.id)
            raise
        return memory.id

    def retrieve(
        self,
        query: str,
        limit: int = 5,
        **filters: Any,
    ) -> list[MemoryItem]:
        """按照语义相关度、时间和重要性检索情景记忆。"""

        if not isinstance(query, str) or not query.strip():
            raise ValueError("episodic memory query cannot be empty.")
        if isinstance(limit, bool) or not isinstance(limit, int) or limit < 1:
            raise ValueError("episodic memory limit must be a positive integer.")

        allowed_filters = {"session_id", "min_importance"}
        unknown_filters = set(filters) - allowed_filters
        if unknown_filters:
            names = ", ".join(sorted(unknown_filters))
            raise ValueError(f"unsupported episodic memory filters: {names}.")

        session_id = filters.get("session_id")
        min_importance = filters.get("min_importance", 0.0)
        if session_id is not None and (
            not isinstance(session_id, str) or not session_id.strip()
        ):
            raise ValueError("episodic memory session_id cannot be empty.")
        if (
            isinstance(min_importance, bool)
            or not isinstance(min_importance, (int, float))
            or not 0 <= min_importance <= 1
        ):
            raise ValueError("min_importance must be between 0 and 1.")

        normalized_session_id = (
            session_id.strip() if session_id is not None else None
        )
        vector = self.embedder.embed_one(query.strip())
        hits = self.vector_store.search(
            vector,
            limit=limit * 5,
            user_id=self.user_id,
            memory_type="episodic",
            session_id=normalized_session_id,
            min_importance=float(min_importance),
        )

        scored: list[tuple[float, MemoryItem]] = []
        for hit, vector_score in hits:
            memory = self.document_store.get(hit.id)
            if memory is None:
                continue
            if memory.user_id != self.user_id:
                continue
            if memory.memory_type != "episodic":
                continue
            if (
                normalized_session_id is not None
                and memory.session_id != normalized_session_id
            ):
                continue
            if memory.importance < min_importance:
                continue
            scored.append((self._calculate_score(memory, vector_score), memory))

        scored.sort(
            key=lambda item: (item[0], item[1].updated_at),
            reverse=True,
        )
        return [memory for _, memory in scored[:limit]]

    def list_memories(
        self,
        limit: int | None = None,
    ) -> list[MemoryItem]:
        """按照时间列出当前用户的情景记忆。"""

        return self.document_store.list_memories(
            user_id=self.user_id,
            memory_type="episodic",
            limit=limit,
        )

    def count(self) -> int:
        """返回当前用户的情景记忆数量。"""

        return self.document_store.count(
            user_id=self.user_id,
            memory_type="episodic",
        )

    def update(
        self,
        memory_id: str,
        content: str | None = None,
        importance: float | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> bool:
        """更新情景记忆，并同步刷新向量和检索元数据。"""

        if content is None and importance is None and metadata is None:
            return False

        current = self.document_store.get(memory_id)
        if current is None or not self._belongs_to_current_memory(current):
            return False

        values = current.to_dict()
        if content is not None:
            values["content"] = content
        if importance is not None:
            values["importance"] = importance
        if metadata is not None:
            values["metadata"] = metadata
        values["updated_at"] = datetime.now()
        updated = MemoryItem.from_dict(values)
        new_vector = self.embedder.embed_one(updated.content)
        old_vector = (
            new_vector
            if updated.content == current.content
            else self.embedder.embed_one(current.content)
        )

        changed = self.document_store.update(
            memory_id,
            content=content,
            importance=importance,
            metadata=metadata,
        )
        if not changed:
            return False

        stored = self.document_store.get(memory_id)
        if stored is None:
            return False
        try:
            self.vector_store.add(stored, new_vector)
        except Exception:
            self.document_store.update(
                memory_id,
                content=current.content,
                importance=current.importance,
                metadata=current.metadata,
            )
            restored = self.document_store.get(memory_id)
            if restored is not None:
                self.vector_store.add(restored, old_vector)
            raise
        return True

    def remove(self, memory_id: str) -> bool:
        """删除当前用户的指定情景记忆。"""

        memory = self.document_store.get(memory_id)
        if memory is None or not self._belongs_to_current_memory(memory):
            return False

        self.document_store.remove(memory_id)
        self.vector_store.remove(memory_id)
        return True

    def clear(self) -> int:
        """清空当前用户的全部情景记忆。"""

        count = self.document_store.clear(
            user_id=self.user_id,
            memory_type="episodic",
        )
        self.vector_store.clear(
            user_id=self.user_id,
            memory_type="episodic",
        )
        return count

    def _belongs_to_current_memory(self, memory: MemoryItem) -> bool:
        """判断记忆是否属于当前用户的情景记忆。"""

        return (
            memory.user_id == self.user_id
            and memory.memory_type == "episodic"
        )

    @staticmethod
    def _calculate_score(memory: MemoryItem, vector_score: float) -> float:
        """结合语义相关度、时间近因性和重要性计算分数。"""

        timezone = memory.created_at.tzinfo
        now = datetime.now(timezone) if timezone is not None else datetime.now()
        age_seconds = max(
            (now - memory.created_at).total_seconds(),
            0.0,
        )
        age_days = age_seconds / 86400
        recency_score = 1 / (1 + age_days)
        base_relevance = float(vector_score) * 0.8 + recency_score * 0.2
        importance_weight = 0.8 + memory.importance * 0.4
        return base_relevance * importance_weight
