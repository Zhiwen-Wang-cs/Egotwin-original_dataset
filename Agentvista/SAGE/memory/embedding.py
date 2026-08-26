"""提供统一的文本 Embedding 调用。"""

from __future__ import annotations

from collections.abc import Sequence

from openai import OpenAI

from .config import EmbeddingConfig


class EmbeddingClient:
    """调用 OpenAI 兼容的百炼 Embedding 接口。"""

    def __init__(self, config: EmbeddingConfig) -> None:
        self.config = config
        self._client = OpenAI(
            api_key=config.api_key,
            base_url=config.base_url,
            timeout=config.timeout,
        )

    def embed(self, texts: str | Sequence[str]) -> list[list[float]]:
        """生成一批文本向量，并检查返回维度。"""

        normalized = [texts] if isinstance(texts, str) else list(texts)
        if not normalized or any(
            not isinstance(text, str) or not text.strip()
            for text in normalized
        ):
            raise ValueError("embedding texts cannot be empty.")

        normalized = [text.strip() for text in normalized]
        vectors: list[list[float]] = []
        for start in range(0, len(normalized), 10):
            batch = normalized[start:start + 10]
            response = self._client.embeddings.create(
                model=self.config.model,
                input=batch,
                dimensions=self.config.dimensions,
            )
            items = sorted(response.data, key=lambda item: item.index)
            if len(items) != len(batch):
                raise RuntimeError(
                    "embedding response count does not match input count."
                )
            vectors.extend(list(item.embedding) for item in items)

        if len(vectors) != len(normalized):
            raise RuntimeError("embedding response count does not match input count.")
        if any(len(vector) != self.config.dimensions for vector in vectors):
            raise RuntimeError("embedding response dimension does not match config.")
        return vectors

    def embed_one(self, text: str) -> list[float]:
        """生成一个文本向量。"""

        return self.embed(text)[0]
