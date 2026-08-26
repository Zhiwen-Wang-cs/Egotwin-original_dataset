"""实现结合知识图谱和向量检索的语义记忆。"""

from __future__ import annotations

from datetime import datetime
from typing import Any

from SAGE.memory.base import BaseMemory, MemoryItem
from SAGE.memory.embedding import EmbeddingClient
from SAGE.memory.extraction import GraphExtractor
from SAGE.memory.graph import Entity, Relation
from SAGE.memory.storage.neo4j_store import Neo4jGraphStore
from SAGE.memory.storage.qdrant_store import QdrantVectorStore


class SemanticMemory(BaseMemory):
    """保存一个用户的知识、偏好、规则和长期指令。"""

    def __init__(
        self,
        user_id: str,
        graph_store: Neo4jGraphStore,
        vector_store: QdrantVectorStore,
        embedder: EmbeddingClient,
        extractor: GraphExtractor,
    ) -> None:
        if not isinstance(user_id, str) or not user_id.strip():
            raise ValueError("semantic memory user_id cannot be empty.")

        self.user_id = user_id.strip()
        self.graph_store = graph_store
        self.vector_store = vector_store
        self.embedder = embedder
        self.extractor = extractor

    def add(self, memory: MemoryItem) -> str:
        """保存语义记忆、知识图谱和文本向量。"""

        if memory.memory_type != "semantic":
            raise ValueError("semantic memory only accepts type 'semantic'.")
        if memory.user_id != self.user_id:
            raise ValueError("memory user_id does not match semantic memory.")

        entities, relations = self.extractor.extract(memory)
        vector = self.embedder.embed_one(memory.content)
        self.graph_store.add_memory(memory)
        try:
            self._write_graph(memory, entities, relations)
            self.vector_store.add(memory, vector)
        except Exception:
            self.graph_store.remove_memory(memory.id)
            raise
        return memory.id

    def retrieve(
        self,
        query: str,
        limit: int = 5,
        **filters: Any,
    ) -> list[MemoryItem]:
        """合并向量和一跳图检索结果并重新排序。"""

        if not isinstance(query, str) or not query.strip():
            raise ValueError("semantic memory query cannot be empty.")
        if isinstance(limit, bool) or not isinstance(limit, int) or limit < 1:
            raise ValueError("semantic memory limit must be a positive integer.")
        unknown_filters = set(filters) - {"min_importance"}
        if unknown_filters:
            names = ", ".join(sorted(unknown_filters))
            raise ValueError(f"unsupported semantic memory filters: {names}.")

        min_importance = filters.get("min_importance", 0.0)
        if (
            isinstance(min_importance, bool)
            or not isinstance(min_importance, (int, float))
            or not 0 <= min_importance <= 1
        ):
            raise ValueError("min_importance must be between 0 and 1.")

        query = query.strip()
        vector = self.embedder.embed_one(query)
        vector_results = self.vector_store.search(
            vector,
            limit=limit * 5,
            user_id=self.user_id,
            memory_type="semantic",
            min_importance=float(min_importance),
        )
        graph_results = self.graph_store.search_related_memories(
            query,
            self.user_id,
            limit=limit * 5,
        )

        scores: dict[str, dict[str, float]] = {}
        for memory, vector_score in vector_results:
            scores.setdefault(
                memory.id,
                {"vector_score": 0.0, "graph_score": 0.0},
            )["vector_score"] = float(vector_score)
        for memory, graph_score in graph_results:
            scores.setdefault(
                memory.id,
                {"vector_score": 0.0, "graph_score": 0.0},
            )["graph_score"] = float(graph_score)

        ranked: list[tuple[float, MemoryItem]] = []
        for memory_id, item_scores in scores.items():
            memory = self.graph_store.get_memory(memory_id)
            if memory is None or not self._belongs_to_current_memory(memory):
                continue
            if memory.importance < min_importance:
                continue
            base_relevance = (
                item_scores["vector_score"] * 0.7
                + item_scores["graph_score"] * 0.3
            )
            importance_weight = 0.8 + memory.importance * 0.4
            ranked.append((base_relevance * importance_weight, memory))

        ranked.sort(
            key=lambda item: (item[0], item[1].updated_at),
            reverse=True,
        )
        return [memory for _, memory in ranked[:limit]]

    def list_memories(
        self,
        limit: int | None = None,
    ) -> list[MemoryItem]:
        """按照时间列出当前用户的语义记忆。"""

        return self.graph_store.list_memories(
            user_id=self.user_id,
            memory_type="semantic",
            limit=limit,
        )

    def count(self) -> int:
        """返回当前用户的语义记忆数量。"""

        return self.graph_store.count_memories(
            user_id=self.user_id,
            memory_type="semantic",
        )

    def update(
        self,
        memory_id: str,
        content: str | None = None,
        importance: float | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> bool:
        """更新语义记忆，并在内容变化时重建图关系。"""

        if content is None and importance is None and metadata is None:
            return False

        current = self.graph_store.get_memory(memory_id)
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

        if updated.content == current.content:
            vector = self.embedder.embed_one(updated.content)
            self.graph_store.add_memory(updated)
            try:
                self.vector_store.add(updated, vector)
            except Exception:
                self.graph_store.add_memory(current)
                self.vector_store.add(current, vector)
                raise
            return True

        old_entities, old_relations = self.extractor.extract(current)
        old_vector = self.embedder.embed_one(current.content)
        new_entities, new_relations = self.extractor.extract(updated)
        new_vector = self.embedder.embed_one(updated.content)

        if not self.graph_store.remove_memory(memory_id):
            return False
        try:
            self.graph_store.add_memory(updated)
            self._write_graph(updated, new_entities, new_relations)
            self.vector_store.add(updated, new_vector)
        except Exception:
            self.graph_store.remove_memory(memory_id)
            self.graph_store.add_memory(current)
            self._write_graph(current, old_entities, old_relations)
            self.vector_store.add(current, old_vector)
            raise
        return True

    def remove(self, memory_id: str) -> bool:
        """删除当前用户的指定语义记忆。"""

        memory = self.graph_store.get_memory(memory_id)
        if memory is None or not self._belongs_to_current_memory(memory):
            return False
        if not self.graph_store.remove_memory(memory_id):
            return False
        self.vector_store.remove(memory_id)
        return True

    def clear(self) -> int:
        """清空当前用户的全部语义记忆。"""

        count = self.graph_store.clear(
            user_id=self.user_id,
            memory_type="semantic",
        )
        self.vector_store.clear(
            user_id=self.user_id,
            memory_type="semantic",
        )
        return count

    def _write_graph(
        self,
        memory: MemoryItem,
        entities: list[Entity],
        relations: list[Relation],
    ) -> None:
        """写入实体、记忆引用和实体关系。"""

        for entity in entities:
            self.graph_store.add_entity(entity)
            if not self.graph_store.link_memory_entity(memory.id, entity.id):
                raise RuntimeError("failed to link memory and graph entity.")
        for relation in relations:
            self.graph_store.add_relation(relation)

    def _belongs_to_current_memory(self, memory: MemoryItem) -> bool:
        """判断记忆是否属于当前用户的语义记忆。"""

        return (
            memory.user_id == self.user_id
            and memory.memory_type == "semantic"
        )
