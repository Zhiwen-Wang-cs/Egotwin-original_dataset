"""使用 SAGE 注册 AgentVista 工具并绑定到单个任务环境。"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from SAGE.tools.base import Tool
from SAGE.tools.registry import ToolRegistry


DEFAULT_DEFINITION_PATH = Path(__file__).with_name("agentvista_tools.json")


def load_tool_registry(
    environment: Any,
    enabled_tools: list[str] | None = None,
    definition_path: str | Path = DEFAULT_DEFINITION_PATH,
) -> ToolRegistry:
    """读取公开定义并把启用工具绑定到当前任务环境。"""

    definitions = json.loads(Path(definition_path).read_text(encoding="utf-8"))
    if not isinstance(definitions, list):
        raise ValueError("AgentVista tool definitions must be a JSON array.")
    enabled = set(enabled_tools) if enabled_tools else None
    registry = ToolRegistry()
    for definition in definitions:
        name = str(definition.get("name", "")).strip()
        if enabled is not None and name not in enabled:
            continue

        def execute(_name: str = name, **arguments: Any) -> Any:
            """把 SAGE 工具参数交给当前任务环境执行。"""

            return environment.execute(_name, arguments)

        registry.register(
            Tool(
                name=name,
                description=str(definition["description"]),
                parameters=definition["parameters"],
                function=execute,
            )
        )
    return registry
