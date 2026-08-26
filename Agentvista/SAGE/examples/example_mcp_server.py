"""演示自定义 MCP 服务端及其客户端调用。"""

import asyncio
import sys

from SAGE.protocols.mcp.client import MCPClient
from SAGE.protocols.mcp.server import MCPServer


def add_numbers(
    first: float,
    second: float,
) -> float:
    """计算两个数字的和。"""

    return first + second


def run_server() -> None:
    """注册计算工具并启动 stdio 服务。"""

    server = MCPServer(
        name="calculator-server",
        description="提供基础计算工具。",
    )
    server.add_tool(add_numbers)
    server.run()


async def run_client() -> None:
    """启动本文件的服务端模式并调用计算工具。"""

    server_command = [
        sys.executable,                      # 当前 Python 解释器
        "-m",                                # 按模块名称运行
        "SAGE.examples.example_mcp_server",  # 当前示例模块
        "--server",                          # 进入 MCP 服务端模式
    ]

    async with MCPClient(server_command) as client:
        tools = await client.list_tools()
        result = await client.call_tool(
            "add_numbers",
            {
                "first": 2.5,
                "second": 3.5,
            },
        )

    tool_names = [
        tool["name"]
        for tool in tools
    ]
    result_text = result["content"][0]["text"]

    print("发现的 MCP 工具：", tool_names)
    print("工具参数：", tools[0]["inputSchema"])
    print("2.5 + 3.5 =", result_text)


def main() -> None:
    """根据启动参数运行服务端或演示客户端。"""

    if "--server" in sys.argv[1:]:
        # 服务端模式不能打印普通内容，避免干扰 stdio 协议。
        run_server()
    else:
        asyncio.run(run_client())


if __name__ == "__main__":
    main()
