"""AgentVista greedy 推理和轨迹兼容测试。"""

from __future__ import annotations

import argparse
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from PIL import Image
from SAGE.core.response import LLMResponse, ToolCall

os.environ.setdefault("XYW_API_URL", "https://example.invalid/v1")
os.environ.setdefault("XYW_API_KEY", "test-key")

from agents.evaluator.run_evaluation import _load_trajectory
from run.infer import run_sample


class SequenceLLM:
    """按顺序返回预置模型回复。"""

    def __init__(self, responses) -> None:
        self.responses = iter(responses)

    def complete(self, messages, tools=None):
        return next(self.responses)


class FakeWebSearch:
    """避免单元测试访问真实搜索服务。"""

    def __init__(self, config=None) -> None:
        self.config = config or {}

    def call(self, params, **kwargs):
        return f"result for {params['query']}"


def _args(root: Path) -> argparse.Namespace:
    return argparse.Namespace(
        output_dir=root / "output",
        image_folder=root / "images",
        max_pixels=2000000,
        min_pixels=40000,
        max_completion_tokens=128,
        temperature=0.0,
        top_p=1.0,
        max_turns=4,
        max_images=16,
        max_total_tokens=4096,
        web_search_max_calls=5,
        image_search_max_calls=3,
    )


class InferTest(unittest.TestCase):
    """验证直接回答和工具后回答两条核心路径。"""

    def _sample(self, root: Path):
        (root / "images").mkdir()
        Image.new("RGB", (32, 32), "white").save(root / "images" / "a.png")
        return {
            "question_id": "agentvista_0000",
            "problem": "<image>question",
            "images": ["a.png"],
        }

    def test_direct_answer_writes_evaluator_compatible_trajectory(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            llm = SequenceLLM([LLMResponse(text="<answer>42</answer>")])
            with patch("run.infer.create_reasoning_llm", return_value=llm):
                result = run_sample(self._sample(root), _args(root), {})
            trajectory_path = root / "output/agentvista_0000/traj.jsonl"
            trajectory = _load_trajectory(trajectory_path)
            first = json.loads(trajectory_path.read_text().splitlines()[0])

        self.assertEqual(result["stop_reason"], "answered")
        self.assertEqual(trajectory["predicted_answer"], "42")
        self.assertNotIn("ground_truth", first)

    def test_executes_only_first_tool_then_continues_reasoning(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            llm = SequenceLLM(
                [
                    LLMResponse(
                        text="searching",
                        tool_calls=[
                            ToolCall("call_1", "web_search", {"query": "one"}),
                            ToolCall("call_2", "visit", {"url": "unused"}),
                        ],
                    ),
                    LLMResponse(text="<answer>done</answer>"),
                ]
            )
            with (
                patch("run.infer.create_reasoning_llm", return_value=llm),
                patch(
                    "run.tool_environment.load_original_tool_class",
                    return_value=FakeWebSearch,
                ),
            ):
                result = run_sample(self._sample(root), _args(root), {})
            trajectory = _load_trajectory(
                root / "output/agentvista_0000/traj.jsonl"
            )

        self.assertEqual(result["final_answer"], "done")
        self.assertEqual(result["tool_calls_count"], 1)
        self.assertEqual(len(trajectory["executed_tool_calls"]), 1)
        self.assertEqual(
            trajectory["executed_tool_calls"][0]["tool_name"], "web_search"
        )

if __name__ == "__main__":
    unittest.main()
