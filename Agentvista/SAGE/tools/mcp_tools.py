"""把 MCP 服务提供的工具转换成 SAGE 工具。"""

from collections.abc import Awaitable, Callable
from typing import Any

from SAGE.protocols.mcp.client import MCPClient

from .base import Tool


def _create_tool_function(
    client: MCPClient,
    tool_name: str,
) -> Callable[..., Awaitable[dict[str, Any]]]:
    """为一个 MCP 工具创建固定名称的异步调用函数。"""

    async def call_mcp_tool(**arguments: Any) -> dict[str, Any]:
        return await client.call_tool(tool_name, arguments)

    return call_mcp_tool


async def create_mcp_tools(
    client: MCPClient,
    namespace: str,
) -> list[Tool]:
    """发现 MCP 工具，并转换成可以注册的 SAGE 工具。

    Args:
        client: 已经连接的 MCP 客户端。
        namespace: 加在工具名称前面的前缀。

    Returns:
        转换完成的 SAGE 工具。
    """

    namespace = namespace.strip()
    if not namespace:
        raise ValueError("MCP tool namespace cannot be empty.")

    definitions = await client.list_tools()
    tools: list[Tool] = []

    for definition in definitions:
        tool_name = definition["name"]
        tools.append(
            Tool(
                name=f"{namespace}_{tool_name}",
                description=(
                    definition.get("description")
                    or f"调用 MCP 工具 {tool_name}。"
                ),
                parameters=definition["inputSchema"],
                function=_create_tool_function(client, tool_name),
            )
        )

    return tools
