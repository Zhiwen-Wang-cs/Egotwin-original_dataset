"""连接 A2A Agent 并发送文本消息。"""

from __future__ import annotations

from typing import Any

import httpx

from a2a.client import (
    A2ACardResolver,
    Client,
    ClientConfig,
    create_client,
)
from a2a.helpers import new_text_message
from a2a.types import AgentCard, Role, SendMessageRequest
from google.protobuf.json_format import MessageToDict
from google.protobuf.message import Message as ProtoMessage


def _to_dict(value: ProtoMessage) -> dict[str, Any]:
    """把 A2A 协议对象转换成普通字典。"""

    return MessageToDict(
        value,
        preserving_proto_field_name=True,
    )


class A2AClient:
    """连接远程 Agent 并通过 A2A 协议发送消息。"""

    def __init__(self, base_url: str) -> None:
        """保存远程 Agent 的基础地址。"""

        if not isinstance(base_url, str) or not base_url.strip():
            raise ValueError("A2A base URL cannot be empty.")

        self.base_url = base_url.strip()
        self._http_client: httpx.AsyncClient | None = None
        self._client: Client | None = None
        self._agent_card: AgentCard | None = None

    async def __aenter__(self) -> A2AClient:
        """获取 Agent Card 并建立 A2A 客户端。"""

        if self._client is not None:
            raise RuntimeError("A2A client is already connected.")

        http_client = httpx.AsyncClient()
        try:
            resolver = A2ACardResolver(
                httpx_client=http_client,
                base_url=self.base_url,
            )
            agent_card = await resolver.get_agent_card()
            client = await create_client(
                agent=agent_card,
                client_config=ClientConfig(
                    streaming=False,
                    httpx_client=http_client,
                ),
            )
        except Exception:
            await http_client.aclose()
            raise

        self._http_client = http_client
        self._agent_card = agent_card
        self._client = client
        return self

    async def __aexit__(
        self,
        exc_type: Any,
        exc_value: Any,
        traceback: Any,
    ) -> None:
        """关闭 A2A 客户端和 HTTP 连接。"""

        client = self._client
        http_client = self._http_client
        self._client = None
        self._http_client = None
        self._agent_card = None

        try:
            if client is not None:
                await client.close()
        finally:
            if http_client is not None:
                await http_client.aclose()

    def get_agent_card(self) -> dict[str, Any]:
        """返回连接时取得的 Agent 名称、能力和服务接口。"""

        if self._agent_card is None:
            raise RuntimeError("A2A client must be used inside 'async with'.")
        return _to_dict(self._agent_card)

    async def send_message(self, content: str) -> dict[str, Any]:
        """发送用户文本，并返回远程 Agent 的最终响应。"""

        if self._client is None:
            raise RuntimeError("A2A client must be used inside 'async with'.")
        if not isinstance(content, str) or not content.strip():
            raise ValueError("A2A message cannot be empty.")

        request = SendMessageRequest(
            message=new_text_message(
                content.strip(),
                role=Role.ROLE_USER,
            )
        )
        response: ProtoMessage | None = None
        async for item in self._client.send_message(request):
            response = item

        if response is None:
            raise RuntimeError("A2A Agent returned no response.")
        return _to_dict(response)
