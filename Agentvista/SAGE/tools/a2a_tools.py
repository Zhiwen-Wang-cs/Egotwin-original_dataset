"""把远程 A2A Agent 转换成 SAGE 工具。"""

from typing import Annotated, Any

from SAGE.protocols.a2a.client import A2AClient

from .base import Tool


def create_a2a_tool(
    name: str,
    description: str,
    agent_url: str,
) -> Tool:
    """创建一个向远程 A2A Agent 发送任务的 SAGE 工具。"""

    async def call_a2a_agent(
        message: Annotated[
            str,
            "发送给远程 Agent 的任务或问题。",
        ],
    ) -> dict[str, Any]:
        async with A2AClient(agent_url) as client:
            return await client.send_message(message)

    return Tool.from_function(
        name=name,
        description=description,
        function=call_a2a_agent,
    )
