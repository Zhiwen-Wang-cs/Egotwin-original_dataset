"""SAGE 工具注册和单调用流程测试。"""

from __future__ import annotations

import unittest
from pathlib import Path

from SAGE.core.response import ToolCall

from run.tool_environment import ToolExecution
from run.tool_pipeline import run_tool_pipeline
from tools.legacy import ORIGINAL_TOOL_ROOT, TOOL_MODULES
from tools.loader import load_tool_registry


class FakeEnvironment:
    """模拟任务级工具环境。"""

    def __init__(self) -> None:
        self.last_execution = None

    def execute(self, name, arguments):
        self.last_execution = ToolExecution(
            tool_name=name,
            parameters=arguments,
            result="ok",
            processed_result="ok",
            feedback_messages=[],
            new_images=[],
        )
        return "ok"

    def tool_message(self, tool_call_id):
        return {"role": "tool", "tool_call_id": tool_call_id, "content": "ok"}


class ToolLoaderTest(unittest.TestCase):
    """验证四个工具定义及其任务环境绑定。"""

    def test_bundles_original_tool_implementations(self) -> None:
        self.assertEqual(ORIGINAL_TOOL_ROOT.parent, Path(__file__).parents[1] / "tools")
        self.assertTrue(
            all((ORIGINAL_TOOL_ROOT / filename).is_file() for filename in TOOL_MODULES.values())
        )

    def test_registers_exact_agentvista_tool_set(self) -> None:
        registry = load_tool_registry(FakeEnvironment())
        self.assertEqual(
            set(registry.list_tools()),
            {"web_search", "image_search", "visit", "code_interpreter"},
        )

    def test_pipeline_executes_one_bound_tool(self) -> None:
        environment = FakeEnvironment()
        registry = load_tool_registry(environment)

        execution, messages = run_tool_pipeline(
            registry,
            environment,
            ToolCall("call_1", "web_search", {"query": "AgentVista"}),
        )

        self.assertEqual(execution.tool_name, "web_search")
        self.assertEqual(execution.parameters, {"query": "AgentVista"})
        self.assertEqual(messages[0]["tool_call_id"], "call_1")


if __name__ == "__main__":
    unittest.main()
