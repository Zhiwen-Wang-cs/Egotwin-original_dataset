"""使用 SQLite 保存完整的结构化记忆。"""

from __future__ import annotations

import json
import sqlite3
from datetime import datetime
from typing import Any

from SAGE.memory.base import MemoryItem, MemoryType
from SAGE.memory.config import SQLiteConfig


class SQLiteDocumentStore:
    """负责 MemoryItem 的结构化持久化。"""

    def __init__(self, config: SQLiteConfig) -> None:
        self.config = config
        self.config.database_path.parent.mkdir(parents=True, exist_ok=True)
        self._initialize()

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(
            self.config.database_path,
            timeout=self.config.timeout,
        )
        connection.row_factory = sqlite3.Row
        return connection

    def _initialize(self) -> None:
        """创建记忆表和常用过滤索引。"""

        with self._connect() as connection:
            connection.executescript(
                """
                CREATE TABLE IF NOT EXISTS memories (
                    id TEXT PRIMARY KEY,
                    content TEXT NOT NULL,
                    memory_type TEXT NOT NULL,
                    importance REAL NOT NULL,
                    user_id TEXT NOT NULL,
                    session_id TEXT,
                    metadata TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS idx_memories_user_type
                    ON memories(user_id, memory_type);
                CREATE INDEX IF NOT EXISTS idx_memories_session
                    ON memories(session_id);
                CREATE INDEX IF NOT EXISTS idx_memories_importance
                    ON memories(importance);
                """
            )

    def add(self, memory: MemoryItem) -> str:
        """保存一条完整记忆。"""

        values = memory.to_dict()
        with self._connect() as connection:
            connection.execute(
                """
                INSERT INTO memories (
                    id, content, memory_type, importance, user_id,
                    session_id, metadata, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    values["id"],
                    values["content"],
                    values["memory_type"],
                    values["importance"],
                    values["user_id"],
                    values["session_id"],
                    json.dumps(values["metadata"], ensure_ascii=False),
                    values["created_at"],
                    values["updated_at"],
                ),
            )
        return memory.id

    def get(self, memory_id: str) -> MemoryItem | None:
        """按照 ID 读取一条记忆。"""

        with self._connect() as connection:
            row = connection.execute(
                "SELECT * FROM memories WHERE id = ?",
                (memory_id,),
            ).fetchone()
        return self._row_to_memory(row) if row is not None else None

    def list_memories(
        self,
        *,
        user_id: str | None = None,
        memory_type: MemoryType | None = None,
        session_id: str | None = None,
        min_importance: float | None = None,
        limit: int | None = None,
    ) -> list[MemoryItem]:
        """使用结构化条件筛选记忆。"""

        clauses: list[str] = []
        parameters: list[Any] = []
        for column, value in (
            ("user_id", user_id),
            ("memory_type", memory_type),
            ("session_id", session_id),
        ):
            if value is not None:
                clauses.append(f"{column} = ?")
                parameters.append(value)
        if min_importance is not None:
            clauses.append("importance >= ?")
            parameters.append(min_importance)

        query = "SELECT * FROM memories"
        if clauses:
            query += " WHERE " + " AND ".join(clauses)
        query += " ORDER BY updated_at DESC"
        if limit is not None:
            if limit < 1:
                raise ValueError("memory limit must be positive.")
            query += " LIMIT ?"
            parameters.append(limit)

        with self._connect() as connection:
            rows = connection.execute(query, parameters).fetchall()
        return [self._row_to_memory(row) for row in rows]

    def update(
        self,
        memory_id: str,
        content: str | None = None,
        importance: float | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> bool:
        """更新指定记忆的可修改字段。"""

        assignments: list[str] = []
        parameters: list[Any] = []
        if content is not None:
            assignments.append("content = ?")
            parameters.append(content)
        if importance is not None:
            assignments.append("importance = ?")
            parameters.append(importance)
        if metadata is not None:
            assignments.append("metadata = ?")
            parameters.append(json.dumps(metadata, ensure_ascii=False))
        if not assignments:
            return False

        assignments.append("updated_at = ?")
        parameters.append(datetime.now().isoformat())
        parameters.append(memory_id)
        with self._connect() as connection:
            cursor = connection.execute(
                f"UPDATE memories SET {', '.join(assignments)} WHERE id = ?",
                parameters,
            )
        return cursor.rowcount > 0

    def remove(self, memory_id: str) -> bool:
        """删除指定记忆。"""

        with self._connect() as connection:
            cursor = connection.execute(
                "DELETE FROM memories WHERE id = ?",
                (memory_id,),
            )
        return cursor.rowcount > 0

    def clear(
        self,
        *,
        user_id: str | None = None,
        memory_type: MemoryType | None = None,
    ) -> int:
        """清空匹配范围内的记忆并返回数量。"""

        clauses: list[str] = []
        parameters: list[Any] = []
        if user_id is not None:
            clauses.append("user_id = ?")
            parameters.append(user_id)
        if memory_type is not None:
            clauses.append("memory_type = ?")
            parameters.append(memory_type)
        query = "DELETE FROM memories"
        if clauses:
            query += " WHERE " + " AND ".join(clauses)
        with self._connect() as connection:
            cursor = connection.execute(query, parameters)
        return cursor.rowcount

    def count(
        self,
        *,
        user_id: str | None = None,
        memory_type: MemoryType | None = None,
    ) -> int:
        """统计匹配范围内的记忆数量。"""

        clauses: list[str] = []
        parameters: list[Any] = []
        if user_id is not None:
            clauses.append("user_id = ?")
            parameters.append(user_id)
        if memory_type is not None:
            clauses.append("memory_type = ?")
            parameters.append(memory_type)
        query = "SELECT COUNT(*) FROM memories"
        if clauses:
            query += " WHERE " + " AND ".join(clauses)
        with self._connect() as connection:
            return int(connection.execute(query, parameters).fetchone()[0])

    @staticmethod
    def _row_to_memory(row: sqlite3.Row) -> MemoryItem:
        """把 SQLite 行转换为统一记忆对象。"""

        return MemoryItem.from_dict(
            {
                "id": row["id"],
                "content": row["content"],
                "memory_type": row["memory_type"],
                "importance": row["importance"],
                "user_id": row["user_id"],
                "session_id": row["session_id"],
                "metadata": json.loads(row["metadata"]),
                "created_at": row["created_at"],
                "updated_at": row["updated_at"],
            }
        )
