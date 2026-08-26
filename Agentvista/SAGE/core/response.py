"""统一的模型返回结果。"""

from dataclasses import dataclass, field
from typing import Any


@dataclass
class ToolCall:
    """保存模型请求执行的一个函数工具及其参数。"""

    id: str
    name: str
    arguments: dict[str, Any]


@dataclass
class LLMResponse:
    """所有 Adapter 统一返回的文本和 Token 用量。"""

    text: str  # 模型文本，也可以是以文本形式返回的 JSON。
    input_tokens: int = 0  # 输入 Token 数量。
    output_tokens: int = 0  # 输出 Token 数量。
    raw_response: Any = field(default=None, repr=False)  # SDK 原始响应。
    tool_calls: list[ToolCall] = field(default_factory=list)  # 模型请求的工具调用。
