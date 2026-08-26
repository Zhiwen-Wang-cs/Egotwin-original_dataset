"""连接 MCP 服务并访问其工具、资源和提示。"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

from mcp import Client, StdioServerParameters
from mcp.client.stdio import stdio_client


def _to_dict(value: Any) -> dict[str, Any]:
    """把 MCP 返回对象转换成普通字典。"""

    return value.model_dump(
        mode="json",
        by_alias=True,
        exclude_none=True,
    )


class MCPClient:
    """统一连接本地命令或远程 URL 提供的 MCP 服务。"""

    def __init__(self, server: str | Sequence[str]) -> None:
        """保存远程 URL 或启动本地服务所需的命令。"""

        if isinstance(server, str):
            if not server.strip():
                raise ValueError("MCP server URL cannot be empty.")
            self._server: str | list[str] = server
        else:
            command = list(server)
            if not command:
                raise ValueError("MCP server command cannot be empty.")
            if not all(isinstance(part, str) and part for part in command):
                raise ValueError("MCP server command parts cannot be empty.")
            self._server = command

        self._client: Client | None = None

    async def __aenter__(self) -> MCPClient:
        """连接 MCP 服务。"""

        if self._client is not None:
            raise RuntimeError("MCP client is already connected.")

        if isinstance(self._server, str):
            client = Client(self._server)
        else:
            parameters = StdioServerParameters(
                command=self._server[0],
                args=self._server[1:],
            )
            client = Client(stdio_client(parameters))

        await client.__aenter__()
        self._client = client
        return self

    async def __aexit__(
        self,
        exc_type: Any,
        exc_value: Any,
        traceback: Any,
    ) -> None:
        """关闭 MCP 连接及其启动的本地进程。"""

        client = self._client
        self._client = None
        if client is not None:
            await client.__aexit__(exc_type, exc_value, traceback)

    def _connected_client(self) -> Client:
        """取得已连接的客户端。"""

        if self._client is None:
            raise RuntimeError("MCP client must be used inside 'async with'.")
        return self._client

    async def list_tools(self) -> list[dict[str, Any]]:
        """返回服务器提供的工具定义。"""

        result = await self._connected_client().list_tools()
        return [_to_dict(tool) for tool in result.tools]

    async def call_tool(
        self,
        name: str,
        arguments: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """调用服务器上的指定工具。"""

        result = await self._connected_client().call_tool(name, arguments)
        return _to_dict(result)

    async def list_resources(self) -> list[dict[str, Any]]:
        """返回服务器提供的资源定义。"""

        result = await self._connected_client().list_resources()
        return [_to_dict(resource) for resource in result.resources]

    async def read_resource(self, uri: str) -> dict[str, Any]:
        """读取指定 URI 对应的资源内容。"""

        result = await self._connected_client().read_resource(uri)
        return _to_dict(result)

    async def list_prompts(self) -> list[dict[str, Any]]:
        """返回服务器提供的提示模板。"""

        result = await self._connected_client().list_prompts()
        return [_to_dict(prompt) for prompt in result.prompts]

    async def get_prompt(
        self,
        name: str,
        arguments: dict[str, str] | None = None,
    ) -> dict[str, Any]:
        """取得指定提示模板生成的消息。"""

        result = await self._connected_client().get_prompt(name, arguments)
        return _to_dict(result)
