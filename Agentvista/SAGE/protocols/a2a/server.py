"""把 SAGE 消息处理函数发布为 A2A 服务。"""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable
from inspect import iscoroutinefunction

import uvicorn
from starlette.applications import Starlette

from a2a.helpers import new_task, new_text_part
from a2a.server.agent_execution import AgentExecutor, RequestContext
from a2a.server.events import EventQueue
from a2a.server.request_handlers import DefaultRequestHandler
from a2a.server.routes import (
    create_agent_card_routes,
    create_jsonrpc_routes,
)
from a2a.server.tasks import InMemoryTaskStore, TaskUpdater
from a2a.types import (
    AgentCapabilities,
    AgentCard,
    AgentInterface,
    AgentSkill,
    TaskState,
)
from a2a.utils.errors import UnsupportedOperationError


MessageHandler = Callable[[str], str | Awaitable[str]]


class _MessageExecutor(AgentExecutor):
    """接收其他 Agent 发来的文字，调用本地处理方法并返回结果。"""

    def __init__(self, handler: MessageHandler) -> None:
        self._handler = handler

    async def execute(
        self,
        context: RequestContext,
        event_queue: EventQueue,
    ) -> None:
        """调用处理函数，并依次返回任务状态和执行结果。"""

        # 建立任务，保存对方发送的原始消息。
        task = new_task(
            task_id=context.task_id,
            context_id=context.context_id,
            state=TaskState.TASK_STATE_SUBMITTED,
            history=[context.message],
        )
        await event_queue.enqueue_event(task)

        updater = TaskUpdater(
            event_queue,
            context.task_id,
            context.context_id,
        )
        await updater.start_work()

        content = context.get_user_input().strip()
        if not content:
            raise ValueError("A2A message must contain text.")

        # SAGE Agent.run 是同步方法，因此在线程中执行。
        if iscoroutinefunction(self._handler):
            result = await self._handler(content)
        else:
            result = await asyncio.to_thread(self._handler, content)

        if not isinstance(result, str):
            raise TypeError("A2A handler must return a string.")

        # Artifact 保存 Agent 真正生成的任务结果。
        await updater.add_artifact(
            [new_text_part(result)],
            name="result",
        )
        await updater.complete()

    async def cancel(
        self,
        context: RequestContext,
        event_queue: EventQueue,
    ) -> None:
        """说明当前服务暂不支持取消正在执行的任务。"""

        raise UnsupportedOperationError(
            "Task cancellation is not supported."
        )


class A2AServer:
    """将本地 Agent 的消息处理方法包装成可通过 A2A 协议访问的 HTTP 服务。"""

    def __init__(
        self,
        name: str,
        description: str,
        version: str,
        skills: list[AgentSkill],
        handler: MessageHandler,
    ) -> None:
        self.name = name
        self.description = description
        self.version = version
        self.skills = skills.copy()
        self.handler = handler

    def create_app(self, base_url: str) -> Starlette:
        """创建发布 Agent Card 并接收 A2A 请求的 HTTP 应用。"""

        agent_card = AgentCard(
            name=self.name,
            description=self.description,
            version=self.version,
            supported_interfaces=[
                AgentInterface(
                    url=base_url.rstrip("/") + "/",
                    protocol_binding="JSONRPC",
                    protocol_version="1.0",
                )
            ],
            capabilities=AgentCapabilities(
                streaming=False,
            ),
            default_input_modes=["text/plain"],
            default_output_modes=["text/plain"],
            skills=self.skills,
        )

        request_handler = DefaultRequestHandler(
            agent_executor=_MessageExecutor(self.handler),
            task_store=InMemoryTaskStore(),
            agent_card=agent_card,
        )

        routes = [
            *create_agent_card_routes(agent_card),
            *create_jsonrpc_routes(
                request_handler,
                rpc_url="/",
            ),
        ]
        return Starlette(routes=routes)

    def run(
        self,
        host: str = "127.0.0.1",
        port: int = 5000,
    ) -> None:
        """启动 A2A HTTP 服务。"""

        base_url = f"http://{host}:{port}"
        uvicorn.run(
            self.create_app(base_url),
            host=host,
            port=port,
        )
