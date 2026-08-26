"""创建供智能体调用的独立笔记工具。"""

from __future__ import annotations

from typing import Annotated, Any

from SAGE.notes.manager import NoteManager, NoteType

from .base import Tool


def create_note_tools(note_manager: NoteManager) -> list[Tool]:
    """创建七个供智能体调用的笔记工具。"""

    def note_create(
        title: Annotated[str, "笔记标题。"],
        content: Annotated[str, "Markdown格式的笔记正文。"],
        note_type: Annotated[NoteType, "笔记的用途类型。"] = "general",
        tags: Annotated[
            list[str] | None,
            "用于分类和过滤笔记的标签。",
        ] = None,
    ) -> dict[str, str]:
        """创建一条结构化笔记。"""

        note_id = note_manager.create_note(
            title=title,
            content=content,
            note_type=note_type,
            tags=tags,
        )
        return {"note_id": note_id}

    def note_read(
        note_id: Annotated[str, "需要读取的笔记ID。"],
    ) -> dict[str, Any]:
        """读取指定笔记的元数据和正文。"""

        return note_manager.read_note(note_id)

    def note_update(
        note_id: Annotated[str, "需要更新的笔记ID。"],
        title: Annotated[str | None, "更新后的笔记标题。"] = None,
        content: Annotated[
            str | None,
            "更新后的Markdown正文。",
        ] = None,
        note_type: Annotated[
            NoteType | None,
            "更新后的笔记用途类型。",
        ] = None,
        tags: Annotated[
            list[str] | None,
            "更新后的完整标签列表；空列表表示清空标签。",
        ] = None,
    ) -> dict[str, bool]:
        """更新指定笔记中已经提供的字段。"""

        updated = note_manager.update_note(
            note_id=note_id,
            title=title,
            content=content,
            note_type=note_type,
            tags=tags,
        )
        return {"updated": updated}

    def note_search(
        query: Annotated[str, "用于匹配笔记标题和正文的查询文字。"],
        limit: Annotated[int, "最多返回的笔记数量。"] = 10,
        note_type: Annotated[
            NoteType | None,
            "只检索指定用途类型的笔记。",
        ] = None,
        tags: Annotated[
            list[str] | None,
            "只检索至少包含一个指定标签的笔记。",
        ] = None,
    ) -> dict[str, Any]:
        """搜索标题或正文中包含查询文字的笔记。"""

        items = note_manager.search_notes(
            query=query,
            limit=limit,
            note_type=note_type,
            tags=tags,
        )
        return {
            "count": len(items),
            "items": items,
        }

    def note_list(
        limit: Annotated[int, "最多返回的笔记数量。"] = 20,
        note_type: Annotated[
            NoteType | None,
            "只列出指定用途类型的笔记。",
        ] = None,
        tags: Annotated[
            list[str] | None,
            "只列出至少包含一个指定标签的笔记。",
        ] = None,
    ) -> dict[str, Any]:
        """按照更新时间倒序列出笔记元数据。"""

        items = note_manager.list_notes(
            note_type=note_type,
            tags=tags,
            limit=limit,
        )
        return {
            "count": len(items),
            "items": items,
        }

    def note_summary() -> dict[str, Any]:
        """取得笔记总数、类型分布和最近更新记录。"""

        return note_manager.get_summary()

    def note_delete(
        note_id: Annotated[str, "需要删除的笔记ID。"],
    ) -> dict[str, bool]:
        """删除指定笔记文件及其索引记录。"""

        deleted = note_manager.delete_note(note_id)
        return {"deleted": deleted}

    return [
        Tool.from_function(
            name="note_create",
            description="创建一条结构化项目笔记。",
            function=note_create,
        ),
        Tool.from_function(
            name="note_read",
            description="读取指定笔记的元数据和正文。",
            function=note_read,
        ),
        Tool.from_function(
            name="note_update",
            description="更新指定笔记的标题、正文、类型或标签。",
            function=note_update,
        ),
        Tool.from_function(
            name="note_search",
            description="搜索标题或正文中包含查询文字的笔记。",
            function=note_search,
        ),
        Tool.from_function(
            name="note_list",
            description="按照类型、标签和更新时间列出笔记。",
            function=note_list,
        ),
        Tool.from_function(
            name="note_summary",
            description="取得笔记数量、类型分布和最近更新记录。",
            function=note_summary,
        ),
        Tool.from_function(
            name="note_delete",
            description="删除指定笔记及其索引记录。",
            function=note_delete,
        ),
    ]
