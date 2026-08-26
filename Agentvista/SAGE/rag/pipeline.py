"""实现文本添加、向量索引和检索的最小 RAG 管道。"""

from __future__ import annotations

import re
from typing import Any
from uuid import NAMESPACE_URL, UUID, uuid5

from qdrant_client import QdrantClient, models

from SAGE.core.llm import LLM
from SAGE.memory.config import QdrantConfig
from SAGE.memory.embedding import EmbeddingClient
from SAGE.rag.chunking import chunk_document
from SAGE.rag.document import Document, DocumentChunk


_DISTANCES = {
    "cosine": models.Distance.COSINE,
    "dot": models.Distance.DOT,
    "euclid": models.Distance.EUCLID,
    "manhattan": models.Distance.MANHATTAN,
}


class RAGPipeline:
    """协调文档分块、文本向量化和 Qdrant 检索。"""

    def __init__(
        self,
        embedder: EmbeddingClient,
        qdrant_config: QdrantConfig,
        chunk_tokens: int = 500,
        overlap_tokens: int = 50,
    ) -> None:
        if embedder.config.dimensions != qdrant_config.vector_size:
            raise ValueError(
                "embedding dimensions must match Qdrant vector size."
            )
        if (
            isinstance(chunk_tokens, bool)
            or not isinstance(chunk_tokens, int)
            or chunk_tokens < 1
        ):
            raise ValueError("chunk_tokens must be a positive integer.")
        if (
            isinstance(overlap_tokens, bool)
            or not isinstance(overlap_tokens, int)
            or overlap_tokens < 0
            or overlap_tokens >= chunk_tokens
        ):
            raise ValueError(
                "overlap_tokens must be non-negative and smaller than "
                "chunk_tokens."
            )

        self.embedder = embedder
        self.config = qdrant_config
        self.chunk_tokens = chunk_tokens
        self.overlap_tokens = overlap_tokens
        self._client = QdrantClient(
            url=qdrant_config.url,
            api_key=qdrant_config.api_key,
            timeout=qdrant_config.timeout,
        )
        self._ensure_collection()

    def add_text(
        self,
        text: str,
        document_id: str | None = None,
        source: str | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> list[DocumentChunk]:
        """切分文本、生成向量，并替换同 ID 文档的旧分块。"""

        document_arguments: dict[str, Any] = {
            "content": text,
            "source": source,
            "metadata": metadata if metadata is not None else {},
        }
        if document_id is not None:
            document_arguments["id"] = document_id
        document = Document(**document_arguments)
        return self.add_document(document)

    def add_document(self, document: Document) -> list[DocumentChunk]:
        """切分文档、生成向量，并替换同 ID 文档的旧分块。"""

        if not isinstance(document, Document):
            raise TypeError("document must be a Document instance.")
        chunks = chunk_document(
            document,
            chunk_tokens=self.chunk_tokens,
            overlap_tokens=self.overlap_tokens,
        )

        embedding_texts = [
            self._embedding_text(chunk)
            for chunk in chunks
        ]
        vectors = self.embedder.embed(embedding_texts)
        if len(vectors) != len(chunks):
            raise RuntimeError(
                "embedding response count does not match document chunks."
            )

        previous_ids = self._document_point_ids(document.id)
        points = [
            models.PointStruct(
                id=self._point_id(chunk.id),
                vector=vector,
                payload=chunk.to_dict(),
            )
            for chunk, vector in zip(chunks, vectors)
        ]
        self._client.upsert(
            collection_name=self.config.collection_name,
            points=points,
            wait=True,
        )

        current_ids = {str(point.id) for point in points}
        obsolete_ids = previous_ids - current_ids
        if obsolete_ids:
            self._client.delete(
                collection_name=self.config.collection_name,
                points_selector=models.PointIdsList(
                    points=sorted(obsolete_ids),
                ),
                wait=True,
            )
        return chunks

    def search(
        self,
        query: str,
        limit: int = 5,
        min_score: float | None = None,
    ) -> list[tuple[DocumentChunk, float]]:
        """按照向量相似度返回文档分块及其分数。"""

        if not isinstance(query, str) or not query.strip():
            raise ValueError("RAG query cannot be empty.")
        if isinstance(limit, bool) or not isinstance(limit, int) or limit < 1:
            raise ValueError("RAG search limit must be a positive integer.")
        if min_score is not None and (
            isinstance(min_score, bool)
            or not isinstance(min_score, (int, float))
        ):
            raise TypeError("RAG min_score must be a number when provided.")

        vector = self.embedder.embed_one(query.strip())
        response = self._client.query_points(
            collection_name=self.config.collection_name,
            query=vector,
            limit=limit,
            score_threshold=(
                float(min_score)
                if min_score is not None
                else None
            ),
            with_payload=True,
            with_vectors=False,
        )
        results: list[tuple[DocumentChunk, float]] = []
        for point in response.points:
            if point.payload is None:
                continue
            results.append(
                (
                    DocumentChunk.from_dict(dict(point.payload)),
                    float(point.score),
                )
            )
        return results

    def search_hyde(
        self,
        query: str,
        llm: LLM,
        limit: int = 5,
        min_score: float | None = None,
    ) -> list[tuple[DocumentChunk, float]]:
        """让模型生成假设答案，并用它代替原问题执行向量检索。"""

        if not isinstance(query, str) or not query.strip():
            raise ValueError("HyDE query cannot be empty.")
        hypothetical_document = self._generate_hyde_document(query, llm)
        return self.search(
            hypothetical_document,
            limit=limit,
            min_score=min_score,
        )

    def search_expanded(
        self,
        query: str,
        llm: LLM | None = None,
        enable_mqe: bool = False,
        mqe_expansions: int = 2,
        enable_hyde: bool = False,
        candidate_pool_multiplier: int = 4,
        limit: int = 5,
        min_score: float | None = None,
    ) -> list[tuple[DocumentChunk, float]]:
        """扩展查询后检索，并将重复分块按最高分合并。"""

        if not isinstance(query, str) or not query.strip():
            raise ValueError("RAG query cannot be empty.")
        if isinstance(limit, bool) or not isinstance(limit, int) or limit < 1:
            raise ValueError("RAG search limit must be a positive integer.")
        if min_score is not None and (
            isinstance(min_score, bool)
            or not isinstance(min_score, (int, float))
        ):
            raise TypeError("RAG min_score must be a number when provided.")
        if enable_mqe and (
            isinstance(mqe_expansions, bool)
            or not isinstance(mqe_expansions, int)
            or mqe_expansions < 1
        ):
            raise ValueError("mqe_expansions must be a positive integer.")
        if (
            isinstance(candidate_pool_multiplier, bool)
            or not isinstance(candidate_pool_multiplier, int)
            or candidate_pool_multiplier < 1
        ):
            raise ValueError(
                "candidate_pool_multiplier must be a positive integer."
            )
        if not enable_mqe and not enable_hyde:
            return self.search(query, limit=limit, min_score=min_score)
        if llm is None:
            raise ValueError("llm is required when MQE or HyDE is enabled.")

        expansions = [query.strip()]
        if enable_mqe:
            expansions.extend(
                self._generate_mqe_queries(query, llm, mqe_expansions)
            )
        if enable_hyde:
            expansions.append(self._generate_hyde_document(query, llm))
        expansions = list(dict.fromkeys(
            item.strip()
            for item in expansions
            if item.strip()
        ))

        pool_size = limit * candidate_pool_multiplier
        per_query = max(1, (pool_size + len(expansions) - 1) // len(expansions))
        merged: dict[str, tuple[DocumentChunk, float]] = {}
        for expansion in expansions:
            for chunk, score in self.search(
                expansion,
                limit=per_query,
                min_score=min_score,
            ):
                chunk_key = chunk.id or (
                    f"{chunk.document_id}:{chunk.chunk_index}"
                )
                previous = merged.get(chunk_key)
                if previous is None or score > previous[1]:
                    merged[chunk_key] = (chunk, score)

        results = sorted(
            merged.values(),
            key=lambda item: item[1],
            reverse=True,
        )
        return results[:limit]

    def remove_document(self, document_id: str) -> int:
        """删除指定文档的全部向量分块，并返回删除数量。"""

        document_id = self._normalize_document_id(document_id)
        query_filter = self._document_filter(document_id)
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
        return int(count)

    def get_stats(self) -> dict[str, Any]:
        """返回当前 RAG 集合名称和分块总数。"""

        count = self._client.count(
            collection_name=self.config.collection_name,
            exact=True,
        ).count
        return {
            "collection_name": self.config.collection_name,
            "chunk_count": int(count),
        }

    def close(self) -> None:
        """关闭 Qdrant 客户端连接。"""

        self._client.close()

    def _ensure_collection(self) -> None:
        """创建 RAG 集合，或校验已有集合的向量配置。"""

        if not self._client.collection_exists(self.config.collection_name):
            self._client.create_collection(
                collection_name=self.config.collection_name,
                vectors_config=models.VectorParams(
                    size=self.config.vector_size,
                    distance=_DISTANCES[self.config.distance],
                ),
            )
        else:
            info = self._client.get_collection(self.config.collection_name)
            vectors = info.config.params.vectors
            if not isinstance(vectors, models.VectorParams):
                raise ValueError(
                    "named Qdrant vectors are not supported by RAGPipeline."
                )
            if (
                vectors.size != self.config.vector_size
                or vectors.distance != _DISTANCES[self.config.distance]
            ):
                raise ValueError(
                    "existing RAG collection vector configuration does not match."
                )

        self._ensure_payload_index()

    def _ensure_payload_index(self) -> None:
        """为按文档更新和删除创建 document_id 索引。"""

        info = self._client.get_collection(self.config.collection_name)
        if "document_id" not in info.payload_schema:
            self._client.create_payload_index(
                collection_name=self.config.collection_name,
                field_name="document_id",
                field_schema=models.PayloadSchemaType.KEYWORD,
                wait=True,
            )

    def _document_point_ids(self, document_id: str) -> set[str]:
        """读取指定文档已有的全部 Qdrant Point ID。"""

        point_ids: set[str] = set()
        offset = None
        while True:
            points, offset = self._client.scroll(
                collection_name=self.config.collection_name,
                scroll_filter=self._document_filter(document_id),
                limit=256,
                offset=offset,
                with_payload=False,
                with_vectors=False,
            )
            point_ids.update(str(point.id) for point in points)
            if offset is None:
                return point_ids

    @staticmethod
    def _document_filter(document_id: str) -> models.Filter:
        """创建按照 document_id 匹配分块的 Qdrant 过滤条件。"""

        return models.Filter(
            must=[
                models.FieldCondition(
                    key="document_id",
                    match=models.MatchValue(value=document_id),
                )
            ]
        )

    @staticmethod
    def _embedding_text(chunk: DocumentChunk) -> str:
        """在正文前加入标题路径，使标题信息参与向量化。"""

        if chunk.heading_path is None:
            return chunk.content
        return f"{chunk.heading_path}\n\n{chunk.content}"

    @staticmethod
    def _generate_mqe_queries(
        query: str,
        llm: LLM,
        count: int,
    ) -> list[str]:
        """让模型生成指定数量的不同查询表达。"""

        response = llm.complete(
            [
                {
                    "role": "system",
                    "content": (
                        "为用户问题生成语义相近或互补的检索表达。"
                        "每行一个，只输出查询文本。"
                    ),
                },
                {
                    "role": "user",
                    "content": f"问题：{query.strip()}\n生成数量：{count}",
                },
            ]
        )
        queries = []
        for line in response.text.splitlines():
            normalized = re.sub(
                r"^\s*(?:[-*•]|\d+[.)、])\s*",
                "",
                line,
            ).strip()
            if normalized:
                queries.append(normalized)
        return queries[:count]

    @staticmethod
    def _generate_hyde_document(query: str, llm: LLM) -> str:
        """让模型生成用于向量检索的假设答案。"""

        response = llm.complete(
            [
                {
                    "role": "system",
                    "content": (
                        "根据用户问题生成一段可能的答案，用于检索真实文档。"
                        "只输出简短、客观并包含关键术语的答案正文。"
                    ),
                },
                {
                    "role": "user",
                    "content": query.strip(),
                },
            ]
        )
        hypothetical_document = response.text.strip()
        if not hypothetical_document:
            raise RuntimeError("HyDE model returned no hypothetical document.")
        return hypothetical_document

    @staticmethod
    def _normalize_document_id(document_id: str) -> str:
        """检查并规范化文档 ID。"""

        if not isinstance(document_id, str) or not document_id.strip():
            raise ValueError("document_id cannot be empty.")
        return document_id.strip()

    @staticmethod
    def _point_id(chunk_id: str | None) -> str:
        """把分块 ID 稳定转换成 Qdrant 支持的 UUID。"""

        if chunk_id is None:
            raise ValueError("chunk id cannot be empty.")
        try:
            return str(UUID(chunk_id))
        except ValueError:
            return str(uuid5(NAMESPACE_URL, chunk_id))
