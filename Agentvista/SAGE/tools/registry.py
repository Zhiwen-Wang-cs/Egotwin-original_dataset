"""注册、查找和执行工具。"""

from typing import Any

from .base import Tool


class ToolRegistry:
    """统一管理当前可以使用的工具。"""

    def __init__(self) -> None:
        """创建一个空的工具注册表。"""

        self._tools: dict[str, Tool] = {}

    def register(self, tool: Tool) -> None:
        """注册一个工具；名称重复时抛出错误。"""

        if not isinstance(tool, Tool):
            raise TypeError("only Tool objects can be registered.")
        if tool.name in self._tools:
            raise ValueError(f"Tool {tool.name!r} is already registered.")

        self._tools[tool.name] = tool

    def unregister(self, name: str) -> bool:
        """移除工具，并返回是否成功找到该工具。"""

        return self._tools.pop(name, None) is not None

    def get(self, name: str) -> Tool:
        """根据名称取得一个工具。"""

        tool = self._tools.get(name)
        if tool is None:
            raise KeyError(f"Tool {name!r} is not registered.")

        return tool

    def list_tools(self) -> list[str]:
        """返回所有已注册工具的名称。"""

        return list(self._tools)

    def get_definitions(self) -> list[dict[str, Any]]:
        """返回所有工具的完整定义。"""

        return [
            tool.to_dict()
            for tool in self._tools.values()
        ]

    def execute(
        self,
        name: str,
        arguments: dict[str, Any],
    ) -> Any:
        """根据名称找到一个工具并执行。"""

        tool = self.get(name)
        return tool.run(arguments)

    async def execute_async(
        self,
        name: str,
        arguments: dict[str, Any],
    ) -> Any:
        """根据名称执行工具，并等待可能产生的异步结果。"""

        tool = self.get(name)
        return await tool.run_async(arguments)
