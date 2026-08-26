"""演示连接文件系统 MCP 服务并执行其读取工具。"""

import asyncio
from pathlib import Path

from SAGE.protocols.mcp.client import MCPClient
from SAGE.tools.mcp_tools import create_mcp_tools
from SAGE.tools.registry import ToolRegistry


async def main() -> None:
    """发现、注册并执行文件系统 MCP 工具。"""

    sage_dir = Path(__file__).resolve().parents[1]
    client = MCPClient([
        "npx",
        "-y",
        "@modelcontextprotocol/server-filesystem",
        str(sage_dir),
    ])

    async with client:
        tools = await create_mcp_tools(
            client,
            namespace="filesystem",
        )

        registry = ToolRegistry()
        for tool in tools:
            registry.register(tool)

        print("发现工具数量：", len(tools))
        print("部分工具名称：", registry.list_tools()[:5])

        result = await registry.execute_async(
            "filesystem_read_text_file",
            {"path": str(sage_dir / "README.md")},
        )

        readme_text = result["content"][0]["text"]
        print("README内容预览：")
        print(readme_text[:300])


if __name__ == "__main__":
    asyncio.run(main())
