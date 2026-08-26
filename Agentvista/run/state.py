"""单个 AgentVista 任务使用的可变运行状态。"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from PIL import Image


@dataclass
class TaskState:
    """保存单路径推理过程中的消息、图片和结束状态。"""

    task_id: str
    question: str
    messages: list[dict[str, Any]]
    image_map: dict[str, Image.Image]
    turn: int = 0
    estimated_tokens: int = 0
    final_answer: str | None = None
    stop_reason: str = ""
    conversation_history: list[dict[str, Any]] = field(default_factory=list)
