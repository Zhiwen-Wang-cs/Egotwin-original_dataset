"""单路径推理消息协议测试。"""

from __future__ import annotations

import json
import unittest

from SAGE.core.response import LLMResponse, ToolCall

from agents.reasoner.reasoner import AgentVistaReasoner


class FakeLLM:
    """记录输入并返回固定模型回复。"""

    def __init__(self, response: LLMResponse) -> None:
        self.response = response
        self.calls = []

    def complete(self, messages, tools=None):
        self.calls.append((messages, tools))
        return self.response


class ReasonerTest(unittest.TestCase):
    """验证只把第一个工具调用写入后续对话。"""

    def test_keeps_only_first_tool_call_in_assistant_message(self) -> None:
        response = LLMResponse(
            text="reasoning",
            input_tokens=10,
            output_tokens=3,
            tool_calls=[
                ToolCall("call_1", "web_search", {"query": "first"}),
                ToolCall("call_2", "visit", {"url": "https://example.com"}),
            ],
        )
        reasoner = AgentVistaReasoner(FakeLLM(response))

        _, message = reasoner.step(
            [{"role": "user", "content": "question"}],
            [{"name": "web_search"}],
        )

        self.assertEqual(len(message["tool_calls"]), 1)
        self.assertEqual(
            message["tool_calls"][0]["function"]["name"], "web_search"
        )
        self.assertEqual(
            json.loads(message["tool_calls"][0]["function"]["arguments"]),
            {"query": "first"},
        )
        self.assertEqual(reasoner.input_tokens, 10)
        self.assertEqual(reasoner.output_tokens, 3)


if __name__ == "__main__":
    unittest.main()
