"""使用 Qdrant 保存和检索记忆向量。"""

from __future__ import annotations

from uuid import NAMESPACE_URL, UUID, uuid5

from qdrant_client import QdrantClient, models

from SAGE.memory.base import MemoryItem, MemoryType
from SAGE.memory.config import QdrantConfig


_DISTANCES = {
    "cosine": models.Distance.COSINE,
    "dot": models.Distance.DOT,
    "euclid": models.Distance.EUCLID,
    "manhattan": models.Distance.MANHATTAN,
}


class QdrantVectorStore:
    """负责文本向量及其记忆元数据的存储。"""

    def __init__(self, config: QdrantConfig) -> None:
        self.config = config
        self._client = QdrantClient(
            url=config.url,
            api_key=config.api_key,
            timeout=config.timeout,
        )
        self._ensure_collection()

    def _ensure_collection(self) -> None:
        """创建集合，或校验现有集合的向量配置。"""

        if not self._client.collection_exists(self.config.collection_name):
            self._client.create_collection(
                collection_name=self.config.collection_name,
                vectors_config=models.VectorParams(
                    size=self.config.vector_size,
                    distance=_DISTANCES[self.config.distance],
                ),
            )
            self._ensure_payload_indexes()
            return

        info = self._client.get_collection(self.config.collection_name)
        vectors = info.config.params.vectors
        if not isinstance(vectors, models.VectorParams):
            raise ValueError("named Qdrant vectors are not supported by this store.")
        expected_distance = _DISTANCES[self.config.distance]
        if (
            vectors.size != self.config.vector_size
            or vectors.distance != expected_distance
        ):
            raise ValueError(
                "existing Qdrant collection vector configuration does not match."
            )
        self._ensure_payload_indexes()

    def _ensure_payload_indexes(self) -> None:
        """为严格模式下需要过滤的字段创建索引。"""

        info = self._client.get_collection(self.config.collection_name)
        indexed_fields = set(info.payload_schema)
        field_schemas = {
            "user_id": models.PayloadSchemaType.KEYWORD,
            "memory_type": models.PayloadSchemaType.KEYWORD,
            "session_id": models.PayloadSchemaType.KEYWORD,
            "importance": models.PayloadSchemaType.FLOAT,
        }
        for field_name, field_schema in field_schemas.items():
            if field_name not in indexed_fields:
                self._client.create_payload_index(
                    collection_name=self.config.collection_name,
                    field_name=field_name,
                    field_schema=field_schema,
                    wait=True,
                )

    def health_check(self) -> bool:
        """检查集合是否可以访问。"""

        return self._client.collection_exists(self.config.collection_name)

    def add(self, memory: MemoryItem, vector: list[float]) -> str:
        """保存一条记忆向量及检索所需元数据。"""

        if len(vector) != self.config.vector_size:
            raise ValueError("Qdrant vector dimension does not match config.")
        self._client.upsert(
            collection_name=self.config.collection_name,
            points=[
                models.PointStruct(
                    id=self._point_id(memory.id),
                    vector=vector,
                    payload=memory.to_dict(),
                )
            ],
            wait=True,
        )
        return memory.id

    def search(
        self,
        vector: list[float],
        *,
        limit: int = 5,
        user_id: str | None = None,
        memory_type: MemoryType | None = None,
        session_id: str | None = None,
        min_importance: float | None = None,
    ) -> list[tuple[MemoryItem, float]]:
        """执行向量检索并应用记忆字段过滤。"""

        if len(vector) != self.config.vector_size:
            raise ValueError("Qdrant query vector dimension does not match config.")
        if limit < 1:
            raise ValueError("Qdrant search limit must be positive.")
        query_filter = self._build_filter(
            user_id=user_id,
            memory_type=memory_type,
            session_id=session_id,
            min_importance=min_importance,
        )
        response = self._client.query_points(
            collection_name=self.config.collection_name,
            query=vector,
            query_filter=query_filter,
            limit=limit,
            with_payload=True,
            with_vectors=False,
        )
        results: list[tuple[MemoryItem, float]] = []
        for point in response.points:
            if point.payload is None:
                continue
            results.append(
                (MemoryItem.from_dict(dict(point.payload)), float(point.score))
            )
        return results

    def remove(self, memory_id: str) -> bool:
        """删除指定记忆向量。"""

        existing = self._client.retrieve(
            collection_name=self.config.collection_name,
            ids=[self._point_id(memory_id)],
            with_payload=False,
            with_vectors=False,
        )
        if not existing:
            return False
        self._client.delete(
            collection_name=self.config.collection_name,
            points_selector=models.PointIdsList(
                points=[self._point_id(memory_id)]
            ),
            wait=True,
        )
        return True

    def clear(
        self,
        *,
        user_id: str | None = None,
        memory_type: MemoryType | None = None,
    ) -> int:
        """清空匹配范围内的向量并返回数量。"""

        query_filter = self._build_filter(
            user_id=user_id,
            memory_type=memory_type,
        ) or models.Filter()
        count = self._client.count(
            collection_name=self.config.collection_name,
            count_filter=query_filter,
            exact=True,
        ).count
        if count:
            self._client.delete(
                collection_name=self.config.collection_name,
                points_selector=models.FilterSelector(filter=query_filter),
                wait=True,
            )
        return count

    def close(self) -> None:
        """关闭 Qdrant 客户端。"""

        self._client.close()

    @staticmethod
    def _point_id(memory_id: str) -> str:
        """把框架记忆 ID 稳定转换为 Qdrant UUID。"""

        try:
            return str(UUID(memory_id))
        except ValueError:
            return str(uuid5(NAMESPACE_URL, memory_id))

    @staticmethod
    def _build_filter(
        *,
        user_id: str | None = None,
        memory_type: MemoryType | None = None,
        session_id: str | None = None,
        min_importance: float | None = None,
    ) -> models.Filter | None:
        """把记忆字段转换为 Qdrant 过滤条件。"""

        conditions: list[models.Condition] = []
        for key, value in (
            ("user_id", user_id),
            ("memory_type", memory_type),
            ("session_id", session_id),
        ):
            if value is not None:
                conditions.append(
                    models.FieldCondition(
                        key=key,
                        match=models.MatchValue(value=value),
                    )
                )
        if min_importance is not None:
            conditions.append(
                models.FieldCondition(
                    key="importance",
                    range=models.Range(gte=min_importance),
                )
            )
        return models.Filter(must=conditions) if conditions else None
