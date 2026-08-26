"""定义知识图谱使用的实体和关系。"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any
from uuid import NAMESPACE_URL, uuid5


def _normalize_identity(value: str) -> str:
    """规范化参与稳定 ID 计算的文本。"""

    return " ".join(value.casefold().split())


@dataclass
class Entity:
    """表示知识图谱中的一个实体节点。"""

    name: str
    entity_type: str
    user_id: str
    metadata: dict[str, Any] = field(default_factory=dict)
    id: str = ""

    def __post_init__(self) -> None:
        """校验字段，并在未提供 ID 时生成稳定 ID。"""

        for field_name in ("name", "entity_type", "user_id"):
            value = getattr(self, field_name)
            if not isinstance(value, str) or not value.strip():
                raise ValueError(f"entity {field_name} cannot be empty.")
            setattr(self, field_name, value.strip())
        if not isinstance(self.metadata, dict):
            raise TypeError("entity metadata must be a dictionary.")
        if not isinstance(self.id, str):
            raise TypeError("entity id must be a string.")

        self.metadata = dict(self.metadata)
        self.id = self.id.strip() or self._create_id()

    def _create_id(self) -> str:
        """根据用户、类型和名称生成稳定 ID。"""

        identity = "\n".join(
            (
                self.user_id,
                _normalize_identity(self.entity_type),
                _normalize_identity(self.name),
            )
        )
        return uuid5(NAMESPACE_URL, f"sage:entity:{identity}").hex

    def to_dict(self) -> dict[str, Any]:
        """转换成适合 Neo4j 参数传递的字典。"""

        return {
            "id": self.id,
            "name": self.name,
            "entity_type": self.entity_type,
            "user_id": self.user_id,
            "metadata": dict(self.metadata),
        }


@dataclass
class Relation:
    """表示两个实体节点之间的有向关系。"""

    source_id: str
    target_id: str
    relation_type: str
    user_id: str
    memory_id: str
    metadata: dict[str, Any] = field(default_factory=dict)
    id: str = ""

    def __post_init__(self) -> None:
        """校验字段，并在未提供 ID 时生成稳定 ID。"""

        required_fields = (
            "source_id",
            "target_id",
            "relation_type",
            "user_id",
            "memory_id",
        )
        for field_name in required_fields:
            value = getattr(self, field_name)
            if not isinstance(value, str) or not value.strip():
                raise ValueError(f"relation {field_name} cannot be empty.")
            setattr(self, field_name, value.strip())
        if not isinstance(self.metadata, dict):
            raise TypeError("relation metadata must be a dictionary.")
        if not isinstance(self.id, str):
            raise TypeError("relation id must be a string.")

        self.metadata = dict(self.metadata)
        self.id = self.id.strip() or self._create_id()

    def _create_id(self) -> str:
        """根据关系两端、类型和来源记忆生成稳定 ID。"""

        identity = "\n".join(
            (
                self.user_id,
                self.source_id,
                _normalize_identity(self.relation_type),
                self.target_id,
                self.memory_id,
            )
        )
        return uuid5(NAMESPACE_URL, f"sage:relation:{identity}").hex

    def to_dict(self) -> dict[str, Any]:
        """转换成适合 Neo4j 参数传递的字典。"""

        return {
            "id": self.id,
            "source_id": self.source_id,
            "target_id": self.target_id,
            "relation_type": self.relation_type,
            "user_id": self.user_id,
            "memory_id": self.memory_id,
            "metadata": dict(self.metadata),
        }
