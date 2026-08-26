"""AgentVista 评测智能体及批量统计测试。"""

from __future__ import annotations

import inspect
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch


os.environ.setdefault("XYW_API_URL", "https://example.invalid/v1")
os.environ.setdefault("XYW_API_KEY", "test-key")

from SAGE.core.agent import Agent

from .evaluator import AgentVistaEvaluator, _parse_evaluation
from .run_evaluation import (
    _build_task_result,
    _calculate_summary,
    _load_scenarios,
    _load_trajectory,
    run_evaluation,
)


class EvaluatorTest(unittest.TestCase):
    def test_uses_project_sage_and_gpt_56_sol(self) -> None:
        project_root = Path(__file__).resolve().parents[2]
        self.assertEqual(
            Path(inspect.getfile(Agent)).resolve(),
            project_root / "SAGE/core/agent.py",
        )
        evaluator = AgentVistaEvaluator()
        self.assertIsInstance(evaluator, Agent)
        self.assertEqual(evaluator.llm.endpoint.name, "XJY")
        self.assertEqual(evaluator.llm.model, "gpt-5.6-sol")

    def test_parse_evaluation_covers_each_actual_action_without_order(self) -> None:
        response = json.dumps(
            {
                "action_judgments": [
                    {
                        "prediction_index": 1,
                        "success": False,
                        "reason": "页面没有提供 goal 所需信息。",
                    },
                    {
                        "prediction_index": 0,
                        "success": True,
                        "reason": "搜索正常返回了查询结果。",
                    },
                ],
                "task_completed": True,
                "task_reason": "答案正确。",
            },
            ensure_ascii=False,
        )

        result = _parse_evaluation(response, prediction_count=2)

        self.assertTrue(result["task_completed"])
        self.assertEqual(len(result["action_judgments"]), 2)

    def test_parse_evaluation_rejects_duplicate_action(self) -> None:
        response = json.dumps(
            {
                "action_judgments": [
                    {
                        "prediction_index": 0,
                        "success": True,
                        "reason": "成功。",
                    },
                    {
                        "prediction_index": 0,
                        "success": False,
                        "reason": "重复判断。",
                    },
                ],
                "task_completed": False,
                "task_reason": "答案错误。",
            },
            ensure_ascii=False,
        )

        with self.assertRaisesRegex(ValueError, "重复"):
            _parse_evaluation(response, prediction_count=2)

    def test_load_scenarios_reads_solution_gt(self) -> None:
        scenarios = [
            {
                "question_id": "agentvista_0002",
                "problem": "Recognize all characters.",
                "solution": "凡此五气者不可食也",
            }
        ]

        with tempfile.TemporaryDirectory() as temp_dir:
            path = Path(temp_dir) / "agentvista.json"
            path.write_text(
                json.dumps(scenarios, ensure_ascii=False),
                encoding="utf-8",
            )
            loaded = _load_scenarios(path)

        self.assertEqual(
            loaded["agentvista_0002"]["ground_truth_answer"],
            "凡此五气者不可食也",
        )

    def test_load_trajectory_extracts_actual_calls_results_and_answer(self) -> None:
        rows = [
            {
                "doc_id": "agentvista_0195",
                "initial_prompt": "Which minimum Core version is required?",
                "ground_truth": "2025.11",
            },
            {
                "turn_idx": 0,
                "tool_call": {
                    "tool_name": "web_search",
                    "parameters": {"query": "ZBT-2 compatibility"},
                    "result": "Home Assistant 2025.11 and newer.",
                },
            },
            {
                "turn_idx": 1,
                "text_output": "<answer>Use Core 2025.11 or newer.</answer>",
            },
        ]

        with tempfile.TemporaryDirectory() as temp_dir:
            path = Path(temp_dir) / "traj.jsonl"
            path.write_text(
                "\n".join(json.dumps(row, ensure_ascii=False) for row in rows),
                encoding="utf-8",
            )
            trajectory = _load_trajectory(path)

        self.assertEqual(trajectory["task_id"], "agentvista_0195")
        self.assertEqual(
            trajectory["executed_tool_calls"][0]["prediction_index"], 0
        )
        self.assertEqual(
            trajectory["executed_tool_calls"][0]["result"],
            "Home Assistant 2025.11 and newer.",
        )
        self.assertEqual(
            trajectory["predicted_answer"], "Use Core 2025.11 or newer."
        )

    def test_task_result_keeps_ams_and_asr_independent(self) -> None:
        trajectory = {
            "task_id": "agentvista_0000",
            "executed_tool_calls": [{"prediction_index": 0}],
        }
        evaluation = {
            "action_judgments": [
                {
                    "prediction_index": 0,
                    "success": True,
                    "reason": "搜索成功。",
                }
            ],
            "task_completed": False,
            "task_reason": "14.73 与 GT 14.75 不一致。",
        }

        result = _build_task_result(trajectory, evaluation)

        self.assertEqual(result["ams"], 1.0)
        self.assertFalse(result["task_completed"])

    def test_task_without_actual_action_has_null_ams(self) -> None:
        trajectory = {"task_id": "agentvista_0002", "executed_tool_calls": []}
        evaluation = {
            "action_judgments": [],
            "task_completed": True,
            "task_reason": "答案正确。",
        }

        result = _build_task_result(trajectory, evaluation)

        self.assertIsNone(result["ams"])
        self.assertTrue(result["task_completed"])

    def test_summary_reports_only_ams_and_asr_as_metrics(self) -> None:
        summary = _calculate_summary(
            [
                {
                    "action_total": 1,
                    "action_success": 1,
                    "task_completed": False,
                },
                {
                    "action_total": 0,
                    "action_success": 0,
                    "task_completed": True,
                },
            ]
        )

        self.assertEqual(summary["ams"], 1.0)
        self.assertEqual(summary["asr"], 0.5)
        self.assertNotIn("joint_success", summary)

    def test_agent_formats_input_and_parses_structured_response(self) -> None:
        response = json.dumps(
            {
                "action_judgments": [],
                "task_completed": True,
                "task_reason": "答案正确。",
            },
            ensure_ascii=False,
        )
        evaluator = AgentVistaEvaluator()

        with patch.object(Agent, "run", return_value=response) as mocked_run:
            result = evaluator.run(
                original_task="Recognize all characters.",
                ground_truth_answer="凡此五气者不可食也",
                executed_tool_calls=[],
                predicted_answer="凡此五气者不可食也",
            )

        self.assertTrue(result["task_completed"])
        self.assertIn("凡此五气者不可食也", mocked_run.call_args.args[0])

    def test_batch_runner_joins_scenarios_and_trajectories(self) -> None:
        scenario = {
            "question_id": "agentvista_0002",
            "problem": "Recognize all characters.",
            "solution": "凡此五气者不可食也",
        }
        rows = [
            {
                "doc_id": "agentvista_0002",
                "initial_prompt": "Recognize all characters.",
                "ground_truth": "凡此五气者不可食也",
            },
            {"turn_idx": 0, "text_output": "<answer>凡此五气者不可食也</answer>"},
        ]
        evaluation = {
            "action_judgments": [],
            "task_completed": True,
            "task_reason": "答案正确。",
        }

        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            scenario_path = root / "agentvista.json"
            scenario_path.write_text(
                json.dumps([scenario], ensure_ascii=False), encoding="utf-8"
            )
            task_dir = root / "output/agentvista_0002"
            task_dir.mkdir(parents=True)
            (task_dir / "traj.jsonl").write_text(
                "\n".join(json.dumps(row, ensure_ascii=False) for row in rows),
                encoding="utf-8",
            )
            result_dir = root / "eval_result"
            with patch.object(
                AgentVistaEvaluator, "run", return_value=evaluation
            ):
                summary = run_evaluation(
                    root / "output", scenario_path, result_dir
                )

            saved_summary = json.loads(
                (result_dir / "summary.json").read_text(encoding="utf-8")
            )

        self.assertEqual(summary, saved_summary)
        self.assertEqual(summary["asr"], 1.0)


if __name__ == "__main__":
    unittest.main()
