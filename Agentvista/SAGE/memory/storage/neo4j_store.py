"""使用 Neo4j 保存语义记忆及其知识关系。"""

from __future__ import annotations

import json

from neo4j import GraphDatabase

from SAGE.memory.base import MemoryItem, MemoryType
from SAGE.memory.config import Neo4jConfig
from SAGE.memory.graph import Entity, Relation


class Neo4jGraphStore:
    """负责语义记忆节点、实体节点和关系的持久化。"""

    def __init__(self, config: Neo4jConfig) -> None:
        self.config = config
        self._driver = GraphDatabase.driver(
            config.uri,
            auth=(config.username, config.password),
            max_connection_lifetime=config.max_connection_lifetime,
            max_connection_pool_size=config.max_connection_pool_size,
            connection_timeout=config.connection_timeout,
        )

    def health_check(self) -> bool:
        """执行最小查询检查连接和认证。"""

        result = self._driver.execute_query(
            "RETURN 1 AS value",
            database_=self.config.database,
        )
        return result.records[0]["value"] == 1

    def ensure_schema(self) -> None:
        """创建框架需要的唯一性约束。"""

        self._driver.execute_query(
            """
            CREATE CONSTRAINT sage_memory_id IF NOT EXISTS
            FOR (memory:Memory) REQUIRE memory.id IS UNIQUE
            """,
            database_=self.config.database,
        )
        self._driver.execute_query(
            """
            CREATE CONSTRAINT vapi_entity_id IF NOT EXISTS
            FOR (entity:Entity) REQUIRE entity.id IS UNIQUE
            """,
            database_=self.config.database,
        )

    def add_memory(self, memory: MemoryItem) -> str:
        """创建或更新一个语义记忆节点。"""

        values = memory.to_dict()
        self._driver.execute_query(
            """
            MERGE (memory:Memory {id: $id})
            SET memory.content = $content,
                memory.memory_type = $memory_type,
                memory.importance = $importance,
                memory.user_id = $user_id,
                memory.session_id = $session_id,
                memory.metadata_json = $metadata_json,
                memory.created_at = datetime($created_at),
                memory.updated_at = datetime($updated_at)
            """,
            id=values["id"],
            content=values["content"],
            memory_type=values["memory_type"],
            importance=values["importance"],
            user_id=values["user_id"],
            session_id=values["session_id"],
            metadata_json=json.dumps(values["metadata"], ensure_ascii=False),
            created_at=values["created_at"],
            updated_at=values["updated_at"],
            database_=self.config.database,
        )
        return memory.id

    def get_memory(self, memory_id: str) -> MemoryItem | None:
        """按照 ID 读取语义记忆节点。"""

        result = self._driver.execute_query(
            """
            MATCH (memory:Memory {id: $memory_id})
            RETURN memory
            """,
            memory_id=memory_id,
            database_=self.config.database,
        )
        if not result.records:
            return None
        return self._node_to_memory(dict(result.records[0]["memory"]))

    def list_memories(
        self,
        *,
        user_id: str | None = None,
        memory_type: MemoryType | None = None,
        limit: int | None = None,
    ) -> list[MemoryItem]:
        """按照用户和类型列出记忆节点。"""

        if limit is not None and (
            isinstance(limit, bool)
            or not isinstance(limit, int)
            or limit < 1
        ):
            raise ValueError("memory limit must be positive.")

        query = """
            MATCH (memory:Memory)
            WHERE ($user_id IS NULL OR memory.user_id = $user_id)
              AND ($memory_type IS NULL OR memory.memory_type = $memory_type)
            RETURN memory
            ORDER BY memory.updated_at DESC
        """
        parameters = {
            "user_id": user_id,
            "memory_type": memory_type,
        }
        if limit is not None:
            query += " LIMIT $limit"
            parameters["limit"] = limit

        result = self._driver.execute_query(
            query,
            parameters_=parameters,
            database_=self.config.database,
        )
        return [
            self._node_to_memory(dict(record["memory"]))
            for record in result.records
        ]

    def count_memories(
        self,
        *,
        user_id: str | None = None,
        memory_type: MemoryType | None = None,
    ) -> int:
        """统计指定用户和类型的记忆节点。"""

        result = self._driver.execute_query(
            """
            MATCH (memory:Memory)
            WHERE ($user_id IS NULL OR memory.user_id = $user_id)
              AND ($memory_type IS NULL OR memory.memory_type = $memory_type)
            RETURN count(memory) AS count
            """,
            user_id=user_id,
            memory_type=memory_type,
            database_=self.config.database,
        )
        return int(result.records[0]["count"]) if result.records else 0

    def add_entity(self, entity: Entity) -> str:
        """创建或更新一个实体节点。"""

        values = entity.to_dict()
        self._driver.execute_query(
            """
            MERGE (entity:Entity {id: $id})
            SET entity.name = $name,
                entity.entity_type = $entity_type,
                entity.user_id = $user_id,
                entity.metadata_json = $metadata_json
            """,
            id=values["id"],
            name=values["name"],
            entity_type=values["entity_type"],
            user_id=values["user_id"],
            metadata_json=json.dumps(values["metadata"], ensure_ascii=False),
            database_=self.config.database,
        )
        return entity.id

    def link_memory_entity(self, memory_id: str, entity_id: str) -> bool:
        """连接属于同一用户的记忆节点和实体节点。"""

        result = self._driver.execute_query(
            """
            MATCH (memory:Memory {id: $memory_id})
            MATCH (entity:Entity {id: $entity_id})
            WHERE memory.user_id = entity.user_id
            MERGE (memory)-[:MENTIONS]->(entity)
            RETURN count(entity) AS linked
            """,
            memory_id=memory_id,
            entity_id=entity_id,
            database_=self.config.database,
        )
        return bool(result.records and result.records[0]["linked"])

    def add_relation(self, relation: Relation) -> str:
        """连接同一用户的两个实体，并记录关系来源。"""

        values = relation.to_dict()
        result = self._driver.execute_query(
            """
            MATCH (source:Entity {
                id: $source_id,
                user_id: $user_id
            })
            MATCH (target:Entity {
                id: $target_id,
                user_id: $user_id
            })
            MATCH (memory:Memory {
                id: $memory_id,
                user_id: $user_id
            })
            MERGE (source)-[relation:RELATED_TO {id: $id}]->(target)
            SET relation.relation_type = $relation_type,
                relation.user_id = $user_id,
                relation.memory_id = $memory_id,
                relation.metadata_json = $metadata_json
            RETURN relation.id AS relation_id
            """,
            id=values["id"],
            source_id=values["source_id"],
            target_id=values["target_id"],
            relation_type=values["relation_type"],
            user_id=values["user_id"],
            memory_id=values["memory_id"],
            metadata_json=json.dumps(values["metadata"], ensure_ascii=False),
            database_=self.config.database,
        )
        if not result.records:
            raise ValueError(
                "relation memory and entities must exist for the same user."
            )
        return str(result.records[0]["relation_id"])

    def search_related_memories(
        self,
        query: str,
        user_id: str,
        limit: int = 5,
    ) -> list[tuple[MemoryItem, float]]:
        """通过查询中出现的实体检索直接和一跳关联记忆。"""

        if not isinstance(query, str) or not query.strip():
            raise ValueError("graph search query cannot be empty.")
        if not isinstance(user_id, str) or not user_id.strip():
            raise ValueError("graph search user_id cannot be empty.")
        if isinstance(limit, bool) or not isinstance(limit, int) or limit < 1:
            raise ValueError("graph search limit must be a positive integer.")

        result = self._driver.execute_query(
            """
            MATCH (matched:Entity {user_id: $user_id})
            WHERE toLower($query) CONTAINS toLower(matched.name)
            MATCH (memory:Memory {
                user_id: $user_id,
                memory_type: 'semantic'
            })-[:MENTIONS]->(mentioned:Entity {user_id: $user_id})
            WHERE mentioned = matched OR EXISTS {
                MATCH (mentioned)-[:RELATED_TO]-(matched)
            }
            WITH memory,
                 max(CASE WHEN mentioned = matched THEN 1.0 ELSE 0.5 END)
                     AS graph_score
            RETURN memory, graph_score
            ORDER BY graph_score DESC,
                     memory.importance DESC,
                     memory.updated_at DESC
            LIMIT $limit
            """,
            query=query.strip(),
            user_id=user_id.strip(),
            limit=limit,
            database_=self.config.database,
        )
        return [
            (
                self._node_to_memory(dict(record["memory"])),
                float(record["graph_score"]),
            )
            for record in result.records
        ]

    def remove_memory(self, memory_id: str) -> bool:
        """删除语义记忆节点及其关联边。"""

        result = self._driver.execute_query(
            """
            MATCH (memory:Memory {id: $memory_id})
            WITH memory, memory.user_id AS user_id
            OPTIONAL MATCH ()-[relation:RELATED_TO]->()
            WHERE relation.memory_id = $memory_id
            WITH memory, user_id, collect(relation) AS relations
            FOREACH (relation IN relations | DELETE relation)
            DETACH DELETE memory
            RETURN user_id
            """,
            memory_id=memory_id,
            database_=self.config.database,
        )
        if not result.records:
            return False
        self._delete_orphan_entities(str(result.records[0]["user_id"]))
        return True

    def clear(
        self,
        *,
        user_id: str | None = None,
        memory_type: MemoryType | None = None,
    ) -> int:
        """清空指定用户和类型的记忆及其关系证据。"""

        result = self._driver.execute_query(
            """
            MATCH (memory:Memory)
            WHERE ($user_id IS NULL OR memory.user_id = $user_id)
              AND ($memory_type IS NULL OR memory.memory_type = $memory_type)
            OPTIONAL MATCH ()-[relation:RELATED_TO]->()
            WHERE relation.memory_id = memory.id
            WITH collect(DISTINCT memory) AS memories,
                 collect(DISTINCT relation) AS relations
            FOREACH (relation IN relations | DELETE relation)
            FOREACH (memory IN memories | DETACH DELETE memory)
            RETURN size(memories) AS removed
            """,
            user_id=user_id,
            memory_type=memory_type,
            database_=self.config.database,
        )
        removed = int(result.records[0]["removed"]) if result.records else 0
        if removed:
            self._delete_orphan_entities(user_id)
        return removed

    def close(self) -> None:
        """关闭 Neo4j 驱动和连接池。"""

        self._driver.close()

    def _delete_orphan_entities(self, user_id: str | None) -> int:
        """删除没有记忆或实体关系引用的孤立实体。"""

        result = self._driver.execute_query(
            """
            MATCH (entity:Entity)
            WHERE ($user_id IS NULL OR entity.user_id = $user_id)
              AND NOT EXISTS {
                  MATCH (:Memory)-[:MENTIONS]->(entity)
              }
              AND NOT EXISTS {
                  MATCH (entity)-[:RELATED_TO]-()
              }
            WITH collect(entity) AS entities
            FOREACH (entity IN entities | DELETE entity)
            RETURN size(entities) AS removed
            """,
            user_id=user_id,
            database_=self.config.database,
        )
        return int(result.records[0]["removed"]) if result.records else 0

    @staticmethod
    def _node_to_memory(node: dict[str, object]) -> MemoryItem:
        """把 Neo4j 节点属性转换成统一记忆对象。"""

        values = dict(node)
        values["metadata"] = json.loads(str(values.pop("metadata_json")))
        for field_name in ("created_at", "updated_at"):
            value = values[field_name]
            to_native = getattr(value, "to_native", None)
            values[field_name] = (
                to_native() if callable(to_native) else str(value)
            )
        return MemoryItem.from_dict(values)
