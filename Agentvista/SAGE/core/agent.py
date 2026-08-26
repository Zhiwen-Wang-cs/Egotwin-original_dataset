"""智能体通用实现。"""

from __future__ import annotations

from typing import Any

from .config import AgentConfig
from .llm import LLM
from .message import Message


class Agent:
    """管理系统提示和对话历史的基础智能体。"""

    def __init__(
        self,
        name: str,
        llm: LLM,
        system_prompt: str | None = None,
        config: AgentConfig | None = None,
    ) -> None:
        self.name = name
        self.llm = llm
        self.system_prompt = system_prompt
        self.config = config or AgentConfig()
        self._history: list[Message] = []
        self.input_tokens = 0
        self.output_tokens = 0

    def run(self, input_value: str | Message) -> str:
        """记录用户输入，调用模型并保存回复。"""

        input_message = (
            input_value
            if isinstance(input_value, Message)
            else Message(content=input_value, role="user")
        )
        self.add_message(input_message)

        messages: list[dict[str, Any]] = []
        if self.system_prompt:
            messages.append({"role": "system", "content": self.system_prompt})
        messages.extend(message.to_dict() for message in self._history)

        response = self.llm.complete(
            messages,
            generation=self.config.generation,
            output=self.config.output,
        )
        self.input_tokens += response.input_tokens
        self.output_tokens += response.output_tokens
        self.add_message(Message(content=response.text, role="assistant"))
        return response.text

    def add_message(self, message: Message) -> None:
        """向对话历史中添加一条消息。"""

        self._history.append(message)

    def clear_history(self) -> None:
        """清空对话历史。"""

        self._history.clear()

    def get_history(self) -> list[Message]:
        """返回对话历史的副本。"""

        return self._history.copy()

    def __str__(self) -> str:
        return f"Agent(name={self.name}, model={self.llm.model})"
