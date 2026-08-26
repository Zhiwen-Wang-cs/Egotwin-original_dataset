"""使用Markdown文件和JSON索引管理结构化笔记。"""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Any, Literal

import yaml


NoteType = Literal[
    "task_state",
    "conclusion",
    "blocker",
    "action",
    "reference",
    "general",
]

_NOTE_TYPES = {
    "task_state",
    "conclusion",
    "blocker",
    "action",
    "reference",
    "general",
}


def _require_text(value: str, parameter_name: str) -> str:
    """检查必需的文本参数，并返回去除首尾空白后的内容。"""

    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{parameter_name} cannot be empty.")
    return value.strip()


def _normalize_tags(tags: list[str] | None) -> list[str]:
    """检查标签列表，并规范每个标签的首尾空白。"""

    if tags is None:
        return []
    if not isinstance(tags, list) or not all(
        isinstance(tag, str) and tag.strip()
        for tag in tags
    ):
        raise ValueError("tags must contain non-empty strings.")
    return [tag.strip() for tag in tags]


def _normalize_note_type(note_type: str) -> str:
    """检查笔记类型是否属于当前支持的类型。"""

    note_type = _require_text(note_type, "note_type")
    if note_type not in _NOTE_TYPES:
        raise ValueError(f"unsupported note type: {note_type!r}.")
    return note_type


def _validate_limit(limit: int) -> None:
    """检查返回数量是否为正整数。"""

    if isinstance(limit, bool) or not isinstance(limit, int) or limit < 1:
        raise ValueError("limit must be a positive integer.")


class NoteManager:
    """在指定目录中创建、检索和管理结构化笔记。"""

    def __init__(self, workspace: str | Path) -> None:
        """初始化笔记目录并读取已有索引。

        Args:
            workspace: 保存Markdown笔记和JSON索引的目录。
        """

        self.workspace = Path(workspace).expanduser().resolve()
        self.workspace.mkdir(parents=True, exist_ok=True)
        self.index_path = self.workspace / "notes_index.json"
        self.index = self._load_index()

    def create_note(
        self,
        title: str,
        content: str,
        note_type: NoteType = "general",
        tags: list[str] | None = None,
    ) -> str:
        """创建一条结构化笔记。

        Args:
            title: 笔记标题。
            content: Markdown格式的笔记正文。
            note_type: 笔记用途类型。
            tags: 用于分类和过滤笔记的标签。

        Returns:
            新笔记的唯一ID。
        """

        title = _require_text(title, "title")
        content = _require_text(content, "content")
        normalized_type = _normalize_note_type(note_type)
        normalized_tags = _normalize_tags(tags)

        now = datetime.now()
        note_id = f"note_{now.strftime('%Y%m%d_%H%M%S_%f')}"
        timestamp = now.isoformat()
        metadata = {
            "id": note_id,
            "title": title,
            "type": normalized_type,
            "tags": normalized_tags,
            "created_at": timestamp,
            "updated_at": timestamp,
        }

        self._note_path(note_id).write_text(
            self._build_markdown(metadata, content),
            encoding="utf-8",
        )
        self.index[note_id] = dict(metadata)
        self._save_index()
        return note_id

    def read_note(self, note_id: str) -> dict[str, Any]:
        """读取指定笔记的元数据和正文。

        Args:
            note_id: 需要读取的笔记ID。

        Returns:
            包含metadata和content的笔记数据。
        """

        note_id = self._require_note(note_id)
        raw_content = self._note_path(note_id).read_text(encoding="utf-8")
        metadata, content = self._parse_markdown(raw_content)
        if metadata.get("id") != note_id:
            raise ValueError(f"note metadata id does not match: {note_id!r}.")
        return {
            "metadata": metadata,
            "content": content,
        }

    def update_note(
        self,
        note_id: str,
        title: str | None = None,
        content: str | None = None,
        note_type: NoteType | None = None,
        tags: list[str] | None = None,
    ) -> bool:
        """更新指定笔记中已经提供的字段。

        Args:
            note_id: 需要更新的笔记ID。
            title: 更新后的标题。
            content: 更新后的Markdown正文。
            note_type: 更新后的笔记类型。
            tags: 更新后的完整标签列表。

        Returns:
            更新成功时返回True。
        """

        note_id = self._require_note(note_id)
        if title is None and content is None and note_type is None and tags is None:
            raise ValueError("at least one note field must be provided.")

        note = self.read_note(note_id)
        metadata = dict(note["metadata"])
        updated_content = note["content"]

        if title is not None:
            metadata["title"] = _require_text(title, "title")
        if content is not None:
            updated_content = _require_text(content, "content")
        if note_type is not None:
            metadata["type"] = _normalize_note_type(note_type)
        if tags is not None:
            metadata["tags"] = _normalize_tags(tags)

        metadata["updated_at"] = datetime.now().isoformat()
        self._note_path(note_id).write_text(
            self._build_markdown(metadata, updated_content),
            encoding="utf-8",
        )
        self.index[note_id] = dict(metadata)
        self._save_index()
        return True

    def search_notes(
        self,
        query: str,
        limit: int = 10,
        note_type: NoteType | None = None,
        tags: list[str] | None = None,
    ) -> list[dict[str, Any]]:
        """搜索标题或正文中包含查询文字的笔记。

        Args:
            query: 用于匹配标题和正文的查询文字。
            limit: 最多返回的笔记数量。
            note_type: 只检索指定类型的笔记。
            tags: 只检索至少包含一个指定标签的笔记。

        Returns:
            按更新时间倒序排列的匹配笔记。
        """

        query = _require_text(query, "query").lower()
        _validate_limit(limit)
        normalized_type = (
            _normalize_note_type(note_type)
            if note_type is not None
            else None
        )
        normalized_tags = set(_normalize_tags(tags))
        results: list[dict[str, Any]] = []

        for note_id, index_metadata in self.index.items():
            if normalized_type and index_metadata.get("type") != normalized_type:
                continue
            if normalized_tags and not normalized_tags.intersection(
                index_metadata.get("tags", [])
            ):
                continue

            note = self.read_note(note_id)
            metadata = note["metadata"]
            content = note["content"]
            title = str(metadata.get("title", ""))
            if query not in title.lower() and query not in content.lower():
                continue

            results.append(
                {
                    "note_id": note_id,
                    "title": title,
                    "type": metadata.get("type"),
                    "tags": list(metadata.get("tags", [])),
                    "content": content,
                    "created_at": metadata.get("created_at"),
                    "updated_at": metadata.get("updated_at"),
                }
            )

        results.sort(key=lambda item: str(item["updated_at"]), reverse=True)
        return results[:limit]

    def list_notes(
        self,
        note_type: NoteType | None = None,
        tags: list[str] | None = None,
        limit: int = 20,
    ) -> list[dict[str, Any]]:
        """按照更新时间倒序列出笔记元数据。

        Args:
            note_type: 只列出指定类型的笔记。
            tags: 只列出至少包含一个指定标签的笔记。
            limit: 最多返回的笔记数量。

        Returns:
            符合过滤条件的笔记元数据。
        """

        _validate_limit(limit)
        normalized_type = (
            _normalize_note_type(note_type)
            if note_type is not None
            else None
        )
        normalized_tags = set(_normalize_tags(tags))
        results: list[dict[str, Any]] = []

        for metadata in self.index.values():
            if normalized_type and metadata.get("type") != normalized_type:
                continue
            if normalized_tags and not normalized_tags.intersection(
                metadata.get("tags", [])
            ):
                continue
            results.append(dict(metadata))

        results.sort(
            key=lambda item: str(item.get("updated_at", "")),
            reverse=True,
        )
        return results[:limit]

    def get_summary(self) -> dict[str, Any]:
        """统计笔记总数、类型分布和最近更新的笔记。"""

        type_distribution: dict[str, int] = {}
        for metadata in self.index.values():
            note_type = str(metadata.get("type", "general"))
            type_distribution[note_type] = (
                type_distribution.get(note_type, 0) + 1
            )

        recent_notes = [
            {
                "id": note["id"],
                "title": note["title"],
                "type": note["type"],
                "updated_at": note["updated_at"],
            }
            for note in self.list_notes(limit=5)
        ]
        return {
            "total_notes": len(self.index),
            "type_distribution": type_distribution,
            "recent_notes": recent_notes,
        }

    def delete_note(self, note_id: str) -> bool:
        """删除指定笔记文件及其索引记录。

        Args:
            note_id: 需要删除的笔记ID。

        Returns:
            删除成功时返回True。
        """

        note_id = self._require_note(note_id)
        note_path = self._note_path(note_id)
        if note_path.exists():
            note_path.unlink()
        del self.index[note_id]
        self._save_index()
        return True

    def _load_index(self) -> dict[str, dict[str, Any]]:
        """读取已有索引；目录首次使用时返回空索引。"""

        if not self.index_path.exists():
            return {}

        data = json.loads(self.index_path.read_text(encoding="utf-8"))
        if not isinstance(data, dict) or not all(
            isinstance(note_id, str) and isinstance(metadata, dict)
            for note_id, metadata in data.items()
        ):
            raise ValueError("notes index must contain note metadata objects.")
        return data

    def _save_index(self) -> None:
        """把当前索引保存为便于人工查看的JSON文件。"""

        self.index_path.write_text(
            json.dumps(self.index, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

    def _require_note(self, note_id: str) -> str:
        """检查笔记ID是否存在于当前索引。"""

        note_id = _require_text(note_id, "note_id")
        if note_id not in self.index:
            raise ValueError(f"note does not exist: {note_id!r}.")
        return note_id

    def _note_path(self, note_id: str) -> Path:
        """根据笔记ID生成仅位于笔记目录中的文件路径。"""

        note_path = (self.workspace / f"{note_id}.md").resolve()
        if note_path.parent != self.workspace:
            raise ValueError("note path must stay inside the workspace.")
        return note_path

    @staticmethod
    def _build_markdown(metadata: dict[str, Any], content: str) -> str:
        """把笔记元数据和正文组合成Markdown文件。"""

        yaml_header = yaml.safe_dump(
            metadata,
            allow_unicode=True,
            sort_keys=False,
        ).strip()
        return f"---\n{yaml_header}\n---\n\n{content.rstrip()}\n"

    @staticmethod
    def _parse_markdown(raw_content: str) -> tuple[dict[str, Any], str]:
        """从Markdown文件中分离YAML元数据和正文。"""

        if not raw_content.startswith("---\n"):
            raise ValueError("note is missing YAML front matter.")
        parts = raw_content.split("---\n", 2)
        if len(parts) != 3:
            raise ValueError("note YAML front matter is incomplete.")

        metadata = yaml.safe_load(parts[1])
        if not isinstance(metadata, dict):
            raise ValueError("note YAML front matter must be an object.")
        for key in ("created_at", "updated_at"):
            value = metadata.get(key)
            if isinstance(value, datetime):
                metadata[key] = value.isoformat()

        return metadata, parts[2].strip()
