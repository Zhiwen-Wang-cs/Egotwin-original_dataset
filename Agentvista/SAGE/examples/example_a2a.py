"""演示把本地 A2A Agent 包装成 SAGE 工具并调用。"""

import asyncio

import uvicorn
from a2a.types import AgentSkill

from SAGE.protocols.a2a.server import A2AServer
from SAGE.tools.a2a_tools import create_a2a_tool
from SAGE.tools.registry import ToolRegistry


HOST = "127.0.0.1"
PORT = 5000
BASE_URL = f"http://{HOST}:{PORT}"


def answer(text: str) -> str:
    """模拟 Agent 处理任务。

    接入真实 Agent 时可将 handler 替换为 agent.run。
    """

    return f"SAGE Agent 已收到：{text}"


async def main() -> None:
    """启动服务端，通过 SAGE 工具发送消息并打印任务结果。"""

    skill = AgentSkill(
        id="question_answering",
        name="问题回答",
        description="接收问题并返回文本回答。",
        tags=["question", "answer"],
        examples=["请介绍一下 SAGE 框架。"],
    )

    server = A2AServer(
        name="sage-assistant",
        description="用于演示 A2A 通信的 SAGE Agent。",
        version="1.0.0",
        skills=[skill],
        handler=answer,
    )

    uvicorn_server = uvicorn.Server(
        uvicorn.Config(
            server.create_app(BASE_URL),
            host=HOST,
            port=PORT,
            log_level="error",
        )
    )
    server_task = asyncio.create_task(uvicorn_server.serve())

    # 等待服务完成端口监听后再调用工具。
    while not uvicorn_server.started:
        if server_task.done():
            await server_task
        await asyncio.sleep(0.05)

    try:
        registry = ToolRegistry()
        registry.register(
            create_a2a_tool(
                name="sage_assistant",
                description="让远程 SAGE Agent 回答问题。",
                agent_url=BASE_URL,
            )
        )
        response = await registry.execute_async(
            "sage_assistant",
            {"message": "请介绍一下 SAGE 框架。"},
        )

        task = response["task"]
        result = task["artifacts"][0]["parts"][0]["text"]

        print("已注册工具：", registry.list_tools())
        print("任务 ID：", task["id"])
        print("任务状态：", task["status"]["state"])
        print("任务结果：", result)
    finally:
        uvicorn_server.should_exit = True
        await server_task


if __name__ == "__main__":
    asyncio.run(main())
