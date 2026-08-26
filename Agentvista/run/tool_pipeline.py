"""执行单轮中模型返回的第一个 AgentVista 工具调用。"""

from __future__ import annotations

from typing import Any

from SAGE.core.response import ToolCall
from SAGE.tools.registry import ToolRegistry

from run.tool_environment import ToolEnvironment, ToolExecution


def run_tool_pipeline(
    registry: ToolRegistry,
    environment: ToolEnvironment,
    tool_call: ToolCall,
) -> tuple[ToolExecution, list[dict[str, Any]]]:
    """执行一个工具，并返回轨迹记录和要追加的模型消息。"""

    registry.execute(tool_call.name, tool_call.arguments)
    execution = environment.last_execution
    if execution is None:
        raise RuntimeError("工具注册表执行后没有产生工具结果。")
    messages = [environment.tool_message(tool_call.id)]
    messages.extend(execution.feedback_messages)
    return execution, messages
