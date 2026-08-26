"""把结构化笔记转换成上下文信息包。"""

from __future__ import annotations

from datetime import datetime
from typing import Any

from SAGE.context.base import ContextPacket, estimate_tokens


def notes_to_context_packets(
    notes: list[dict[str, Any]],
) -> list[ContextPacket]:
    """将笔记搜索结果转换成上下文信息包。

    Args:
        notes: NoteManager.search_notes()返回的笔记列表。

    Returns:
        可以传给ContextBuilder的上下文信息包。
    """

    packets: list[ContextPacket] = []
    for note in notes:
        content = f"[笔记：{note['title']}]\n{note['content']}"
        packets.append(
            ContextPacket(
                content=content,
                timestamp=datetime.fromisoformat(note["updated_at"]),
                token_count=estimate_tokens(content),
                relevance_score=0.75,
                metadata={
                    "type": "note",
                    "note_id": note["note_id"],
                    "note_type": note["type"],
                    "tags": list(note["tags"]),
                },
            )
        )
    return packets
