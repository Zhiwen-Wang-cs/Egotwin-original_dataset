"""智能体内部使用的文本和多模态消息。"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Literal

from .media import (
    ImageDetail,
    MediaInput,
    MediaSourceType,
    image_input,
    video_input,
)


MessageRole = Literal["user", "assistant", "system", "tool"]
MessageContent = str | list[dict[str, Any]]


@dataclass
class Message:
    """保存一条文本消息及其图片或视频附件。"""

    content: MessageContent
    role: MessageRole
    timestamp: datetime = field(default_factory=datetime.now)
    metadata: dict[str, Any] = field(default_factory=dict)
    attachments: list[MediaInput] = field(default_factory=list)

    def add_image(
        self,
        source: str,
        source_type: MediaSourceType,
        detail: ImageDetail | None = None,
    ) -> None:
        """添加图片；file 自动编码本地文件，url 使用在线地址。"""

        self.attachments.append(image_input(source, source_type, detail))

    def add_video(self, source: str, source_type: MediaSourceType) -> None:
        """添加视频；file 自动编码本地文件，url 使用在线地址。"""

        self.attachments.append(video_input(source, source_type))

    def to_dict(self) -> dict[str, Any]:
        """纯文本直接返回；有附件时组合成文本、图片和视频列表。"""

        if self.attachments:
            content = (
                [{"type": "text", "text": self.content}]
                if isinstance(self.content, str)
                else [dict(item) for item in self.content]
            )
            content.extend(item.to_dict() for item in self.attachments)
            return {
                "role": self.role,
                "content": content,
            }

        return {
            "role": self.role,
            "content": self.content,
        }

    def __str__(self) -> str:
        """返回便于阅读的消息角色和内容。"""

        return f"[{self.role}] {self.content}"
