"""将 Python 函数发布为 MCP 工具。"""

from collections.abc import Callable
from typing import Any

from mcp.server import MCPServer as SDKMCPServer


class MCPServer:
    """管理并启动 SAGE 自定义 MCP 服务。"""

    def __init__(
        self,
        name: str,
        description: str | None = None,
    ) -> None:
        """创建一个尚未启动的 MCP 服务。"""

        self._server = SDKMCPServer(
            name=name,
            description=description,
        )

    def add_tool(
        self,
        function: Callable[..., Any],
        name: str | None = None,
        description: str | None = None,
    ) -> None:
        """将一个有类型标注的 Python 函数注册为 MCP 工具。"""

        self._server.add_tool(
            function,
            name=name,
            description=description,
        )

    def run(self) -> None:
        """通过标准输入输出启动 MCP 服务。"""

        self._server.run(
            transport="stdio",
        )
