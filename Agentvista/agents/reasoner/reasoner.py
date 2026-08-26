"""基于 SAGE LLM 实现单步 AgentVista 推理。"""

from __future__ import annotations

import json
from typing import Any

from SAGE.core.llm import LLM
from SAGE.core.response import LLMResponse, ToolCall


def _tool_call_dict(tool_call: ToolCall) -> dict[str, Any]:
    """把 SAGE 工具调用转换成后续对话需要的接口格式。"""

    return {
        "id": tool_call.id,
        "type": "function",
        "function": {
            "name": tool_call.name,
            "arguments": json.dumps(tool_call.arguments, ensure_ascii=False),
        },
    }


def _reasoning_details(response: LLMResponse) -> Any:
    """从原始回复中保留模型服务返回的思考签名。"""

    raw = response.raw_response
    choices = raw.get("choices", []) if isinstance(raw, dict) else getattr(raw, "choices", [])
    if not choices:
        return None
    choice = choices[0]
    message = (
        choice.get("message")
        if isinstance(choice, dict)
        else getattr(choice, "message", None)
    )
    if message is None:
        return None
    if isinstance(message, dict):
        return message.get("reasoning_details")
    return getattr(message, "reasoning_details", None)


class AgentVistaReasoner:
    """执行一次模型调用并维护 AgentVista 兼容消息。"""

    def __init__(self, llm: LLM) -> None:
        """使用指定 SAGE 模型创建推理智能体。"""

        self.llm = llm
        self.input_tokens = 0
        self.output_tokens = 0

    def step(
        self,
        messages: list[dict[str, Any]],
        tool_definitions: list[dict[str, Any]],
    ) -> tuple[LLMResponse, dict[str, Any]]:
        """执行一步推理并返回模型回复和助手消息。"""

        response = self.llm.complete(messages, tools=tool_definitions)
        self.input_tokens += response.input_tokens
        self.output_tokens += response.output_tokens

        first_tool_call = response.tool_calls[0] if response.tool_calls else None
        assistant_message: dict[str, Any] = {
            "role": "assistant",
            "content": response.text,
        }
        if first_tool_call is not None:
            assistant_message["tool_calls"] = [_tool_call_dict(first_tool_call)]
        details = _reasoning_details(response)
        if details:
            assistant_message["reasoning_details"] = details
        return response, assistant_message
