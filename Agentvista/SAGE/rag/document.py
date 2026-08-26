"""定义 RAG 文档和分块的统一数据格式。"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any
from uuid import NAMESPACE_URL, uuid4, uuid5


@dataclass
class Document:
    """保存一份转换成 Markdown 的完整文档。"""

    content: str
    source: str | None = None
    metadata: dict[str, Any] = field(default_factory=dict)
    id: str = field(default_factory=lambda: uuid4().hex)

    def __post_init__(self) -> None:
        """检查并规范化文档字段。"""

        if not isinstance(self.content, str) or not self.content.strip():
            raise ValueError("document content cannot be empty.")
        if not isinstance(self.id, str) or not self.id.strip():
            raise ValueError("document id cannot be empty.")
        if self.source is not None and (
            not isinstance(self.source, str) or not self.source.strip()
        ):
            raise ValueError("document source cannot be empty when provided.")
        if not isinstance(self.metadata, dict):
            raise TypeError("document metadata must be a dictionary.")

        self.content = self.content.strip()
        self.id = self.id.strip()
        if self.source is not None:
            self.source = self.source.strip()
        self.metadata = dict(self.metadata)

    def to_dict(self) -> dict[str, Any]:
        """转换成适合存储的字典。"""

        return {
            "id": self.id,
            "content": self.content,
            "source": self.source,
            "metadata": dict(self.metadata),
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Document:
        """从字典恢复一份文档。"""

        return cls(**dict(data))


@dataclass
class DocumentChunk:
    """保存一份文档中的可检索分块。"""

    document_id: str
    content: str
    chunk_index: int
    start: int
    end: int
    heading_path: str | None = None
    metadata: dict[str, Any] = field(default_factory=dict)
    id: str | None = None

    def __post_init__(self) -> None:
        """检查字段，并在需要时生成稳定的分块 ID。"""

        if not isinstance(self.document_id, str) or not self.document_id.strip():
            raise ValueError("chunk document_id cannot be empty.")
        if not isinstance(self.content, str) or not self.content.strip():
            raise ValueError("chunk content cannot be empty.")
        if (
            isinstance(self.chunk_index, bool)
            or not isinstance(self.chunk_index, int)
            or self.chunk_index < 0
        ):
            raise ValueError("chunk_index must be a non-negative integer.")
        if (
            isinstance(self.start, bool)
            or not isinstance(self.start, int)
            or self.start < 0
        ):
            raise ValueError("chunk start must be a non-negative integer.")
        if (
            isinstance(self.end, bool)
            or not isinstance(self.end, int)
            or self.end <= self.start
        ):
            raise ValueError("chunk end must be greater than start.")
        if self.heading_path is not None and (
            not isinstance(self.heading_path, str)
            or not self.heading_path.strip()
        ):
            raise ValueError("chunk heading_path cannot be empty when provided.")
        if not isinstance(self.metadata, dict):
            raise TypeError("chunk metadata must be a dictionary.")

        self.document_id = self.document_id.strip()
        self.content = self.content.strip()
        if self.heading_path is not None:
            self.heading_path = self.heading_path.strip()
        self.metadata = dict(self.metadata)

        if self.id is None:
            identity = (
                f"sage-rag-chunk:{self.document_id}:"
                f"{self.chunk_index}:{self.content}"
            )
            self.id = uuid5(NAMESPACE_URL, identity).hex
        elif not isinstance(self.id, str) or not self.id.strip():
            raise ValueError("chunk id cannot be empty when provided.")
        else:
            self.id = self.id.strip()

    def to_dict(self) -> dict[str, Any]:
        """转换成适合存储和检索的字典。"""

        return {
            "id": self.id,
            "document_id": self.document_id,
            "content": self.content,
            "chunk_index": self.chunk_index,
            "start": self.start,
            "end": self.end,
            "heading_path": self.heading_path,
            "metadata": dict(self.metadata),
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> DocumentChunk:
        """从字典恢复一个文档分块。"""

        return cls(**dict(data))
