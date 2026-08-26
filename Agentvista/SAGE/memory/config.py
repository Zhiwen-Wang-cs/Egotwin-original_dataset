"""定义记忆存储和嵌入服务的连接配置。"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path


def _required_env(name: str) -> str:
    """读取必需的环境变量。"""

    value = os.environ.get(name, "").strip()
    if not value:
        raise ValueError(f"environment variable {name} is required.")
    return value


def _positive_int(value: str, name: str) -> int:
    """把环境变量转换为正整数。"""

    try:
        number = int(value)
    except ValueError as exc:
        raise ValueError(f"environment variable {name} must be an integer.") from exc
    if number < 1:
        raise ValueError(f"environment variable {name} must be positive.")
    return number


@dataclass
class EmbeddingConfig:
    """百炼文本嵌入服务配置。"""

    base_url: str
    api_key: str = field(repr=False)
    model: str = "text-embedding-v4"
    dimensions: int = 1024
    timeout: float = 30.0

    def __post_init__(self) -> None:
        self.base_url = self.base_url.strip().rstrip("/")
        self.model = self.model.strip()
        if not self.base_url or not self.api_key or not self.model:
            raise ValueError("embedding base_url, api_key, and model are required.")
        if self.dimensions < 1 or self.timeout <= 0:
            raise ValueError("embedding dimensions and timeout must be positive.")

    @classmethod
    def from_env(cls) -> EmbeddingConfig:
        """从 SAGE Embedding 环境变量创建配置。"""

        return cls(
            base_url=_required_env("SAGE_EMBEDDING_BASE_URL"),
            api_key=_required_env("SAGE_EMBEDDING_API_KEY"),
            model=_required_env("SAGE_EMBEDDING_MODEL"),
            dimensions=_positive_int(
                _required_env("SAGE_EMBEDDING_DIMENSIONS"),
                "SAGE_EMBEDDING_DIMENSIONS",
            ),
        )


@dataclass
class QdrantConfig:
    """Qdrant 向量数据库配置。"""

    url: str
    api_key: str = field(repr=False)
    collection_name: str = "sage_memory_vectors"
    vector_size: int = 1024
    distance: str = "cosine"
    timeout: int = 30

    def __post_init__(self) -> None:
        self.url = self.url.strip().rstrip("/")
        self.collection_name = self.collection_name.strip()
        self.distance = self.distance.strip().lower()
        if not self.url or not self.api_key or not self.collection_name:
            raise ValueError("Qdrant url, api_key, and collection_name are required.")
        if self.vector_size < 1 or self.timeout < 1:
            raise ValueError("Qdrant vector_size and timeout must be positive.")
        if self.distance not in {"cosine", "dot", "euclid", "manhattan"}:
            raise ValueError(f"unsupported Qdrant distance: {self.distance!r}.")

    @classmethod
    def from_env(cls) -> QdrantConfig:
        """从 Qdrant 环境变量创建配置。"""

        return cls(
            url=_required_env("QDRANT_URL"),
            api_key=_required_env("QDRANT_API_KEY"),
            collection_name=_required_env("QDRANT_COLLECTION"),
            vector_size=_positive_int(
                _required_env("QDRANT_VECTOR_SIZE"),
                "QDRANT_VECTOR_SIZE",
            ),
            distance=_required_env("QDRANT_DISTANCE"),
            timeout=_positive_int(
                _required_env("QDRANT_TIMEOUT"),
                "QDRANT_TIMEOUT",
            ),
        )


@dataclass
class Neo4jConfig:
    """Neo4j 图数据库配置。"""

    uri: str
    username: str
    password: str = field(repr=False)
    database: str = "neo4j"
    max_connection_lifetime: int = 3600
    max_connection_pool_size: int = 50
    connection_timeout: int = 60

    def __post_init__(self) -> None:
        self.uri = self.uri.strip()
        self.username = self.username.strip()
        self.database = self.database.strip()
        if not self.uri or not self.username or not self.password or not self.database:
            raise ValueError(
                "Neo4j uri, username, password, and database are required."
            )
        if min(
            self.max_connection_lifetime,
            self.max_connection_pool_size,
            self.connection_timeout,
        ) < 1:
            raise ValueError("Neo4j connection settings must be positive.")

    @classmethod
    def from_env(cls) -> Neo4jConfig:
        """从 Neo4j 环境变量创建配置。"""

        return cls(
            uri=_required_env("NEO4J_URI"),
            username=_required_env("NEO4J_USERNAME"),
            password=_required_env("NEO4J_PASSWORD"),
            database=_required_env("NEO4J_DATABASE"),
            max_connection_lifetime=_positive_int(
                _required_env("NEO4J_MAX_CONNECTION_LIFETIME"),
                "NEO4J_MAX_CONNECTION_LIFETIME",
            ),
            max_connection_pool_size=_positive_int(
                _required_env("NEO4J_MAX_CONNECTION_POOL_SIZE"),
                "NEO4J_MAX_CONNECTION_POOL_SIZE",
            ),
            connection_timeout=_positive_int(
                _required_env("NEO4J_CONNECTION_TIMEOUT"),
                "NEO4J_CONNECTION_TIMEOUT",
            ),
        )


@dataclass
class SQLiteConfig:
    """SQLite 结构化记忆存储配置。"""

    database_path: Path
    timeout: float = 30.0

    def __post_init__(self) -> None:
        self.database_path = Path(self.database_path).expanduser()
        if self.timeout <= 0:
            raise ValueError("SQLite timeout must be positive.")
