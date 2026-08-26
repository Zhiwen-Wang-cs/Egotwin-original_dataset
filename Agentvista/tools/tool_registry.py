"""加载原始 AgentVista 工具使用的兼容注册器。"""

from __future__ import annotations

from typing import Any


TOOL_REGISTRY: dict[str, type[Any]] = {}


def register_tool(name: str | None = None):
    """返回兼容原始工具类的注册装饰器。"""

    def decorator(cls: type[Any]) -> type[Any]:
        """使用显式名称或工具类名称完成注册。"""

        tool_name = name or cls.name
        TOOL_REGISTRY[tool_name] = cls
        cls.name = tool_name
        return cls

    return decorator


def get_tool(name: str) -> type[Any]:
    """根据名称返回已加载的原始工具类。"""

    try:
        return TOOL_REGISTRY[name]
    except KeyError as exc:
        raise ValueError(f"Tool {name!r} is not registered.") from exc


def list_tools() -> list[str]:
    """返回已经加载的原始工具名称。"""

    return list(TOOL_REGISTRY)
