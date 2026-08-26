"""批量运行 AgentVista 评测智能体并计算 AMS 和 ASR。"""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path
from typing import Any

from .evaluator import AgentVistaEvaluator


EVALUATOR_MODEL = "gpt-5.6-sol"


def _load_scenarios(path: Path) -> dict[str, dict[str, Any]]:
    """读取场景级任务和答案 Ground Truth。"""

    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, list):
        raise ValueError(f"{path} 必须包含 JSON 数组。")

    scenarios = {}
    for item in data:
        if not isinstance(item, dict):
            raise ValueError(f"{path} 包含非对象场景。")
        task_id = item.get("question_id")
        instruction = item.get("problem")
        ground_truth_answer = item.get("solution")
        if not isinstance(task_id, str) or not isinstance(instruction, str):
            raise ValueError(f"{path} 包含无效 question_id 或 problem。")
        if task_id in scenarios:
            raise ValueError(f"{path} 包含重复 question_id：{task_id}")
        if not isinstance(ground_truth_answer, str) or not ground_truth_answer:
            raise ValueError(f"{task_id} 包含无效 solution。")
        scenarios[task_id] = {
            "task_id": task_id,
            "original_task": instruction,
            "ground_truth_answer": ground_truth_answer,
        }
    return scenarios


def _extract_predicted_answer(rows: list[dict[str, Any]]) -> str:
    answers = []
    for row in rows:
        text_output = row.get("text_output")
        if not isinstance(text_output, str):
            continue
        answers.extend(
            match.strip()
            for match in re.findall(
                r"<answer>\s*(.*?)\s*</answer>",
                text_output,
                re.DOTALL | re.IGNORECASE,
            )
        )
    return answers[-1] if answers else ""


def _load_trajectory(path: Path) -> dict[str, Any]:
    """读取实际工具调用、结果和最终答案。"""

    rows = [
        json.loads(line)
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    if not rows:
        raise ValueError(f"轨迹文件为空：{path}")

    task_id = rows[0].get("doc_id")
    if not isinstance(task_id, str):
        raise ValueError(f"{path} 缺少有效的 doc_id。")

    executed_tool_calls = []
    for row in rows[1:]:
        tool_call = row.get("tool_call")
        if not isinstance(tool_call, dict):
            continue
        tool_name = tool_call.get("tool_name")
        parameters = tool_call.get("parameters")
        if not isinstance(tool_name, str) or not isinstance(parameters, dict):
            raise ValueError(f"{path} 包含格式错误的实际工具调用。")
        if tool_name == "submit_answer":
            continue
        executed_tool_calls.append(
            {
                "prediction_index": len(executed_tool_calls),
                "tool_name": tool_name,
                "parameters": parameters,
                "result": tool_call.get("result", ""),
            }
        )

    return {
        "task_id": task_id,
        "executed_tool_calls": executed_tool_calls,
        "predicted_answer": _extract_predicted_answer(rows),
    }


def _build_task_result(
    trajectory: dict[str, Any],
    evaluation: dict[str, Any],
) -> dict[str, Any]:
    action_total = len(trajectory["executed_tool_calls"])
    action_success = sum(
        judgment["success"] for judgment in evaluation["action_judgments"]
    )
    return {
        "task_id": trajectory["task_id"],
        "action_total": action_total,
        "action_success": action_success,
        "ams": action_success / action_total if action_total else None,
        "task_completed": evaluation["task_completed"],
        "action_judgments": evaluation["action_judgments"],
        "task_reason": evaluation["task_reason"],
    }


def _calculate_summary(results: list[dict[str, Any]]) -> dict[str, Any]:
    action_total = sum(result["action_total"] for result in results)
    action_success = sum(result["action_success"] for result in results)
    task_completed = sum(result["task_completed"] for result in results)
    return {
        "evaluator_model": EVALUATOR_MODEL,
        "total_tasks": len(results),
        "action_total": action_total,
        "action_success": action_success,
        "ams": action_success / action_total if action_total else None,
        "asr": task_completed / len(results) if results else None,
    }


def run_evaluation(
    output_root: Path,
    scenario_path: Path,
    result_dir: Path,
) -> dict[str, Any]:
    scenarios = _load_scenarios(scenario_path)
    trajectory_paths = sorted(output_root.glob("agentvista_*/traj.jsonl"))
    trajectories = {
        trajectory["task_id"]: trajectory
        for trajectory in map(_load_trajectory, trajectory_paths)
    }
    if set(trajectories) != set(scenarios):
        raise ValueError("场景 GT 与输出轨迹的 task_id 不完全一致。")

    evaluator = AgentVistaEvaluator()
    results = []
    for task_id, scenario in scenarios.items():
        trajectory = trajectories[task_id]
        evaluation = evaluator.run(
            original_task=scenario["original_task"],
            ground_truth_answer=scenario["ground_truth_answer"],
            executed_tool_calls=trajectory["executed_tool_calls"],
            predicted_answer=trajectory["predicted_answer"],
        )
        results.append(_build_task_result(trajectory, evaluation))

    summary = _calculate_summary(results)
    result_dir.mkdir(parents=True, exist_ok=True)
    (result_dir / "evaluation_results.jsonl").write_text(
        "".join(json.dumps(result, ensure_ascii=False) + "\n" for result in results),
        encoding="utf-8",
    )
    (result_dir / "summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    return summary


def main() -> None:
    project_dir = Path(__file__).resolve().parents[2]
    parser = argparse.ArgumentParser(description="评测 AgentVista 轨迹")
    parser.add_argument("--output-root", type=Path, required=True)
    parser.add_argument(
        "--gt-file",
        "--scenario-file",
        dest="gt_file",
        type=Path,
        default=project_dir / "data" / "test.json",
    )
    parser.add_argument(
        "--result-dir",
        type=Path,
        default=project_dir / "eval_result" / EVALUATOR_MODEL,
    )
    args = parser.parse_args()

    summary = run_evaluation(
        args.output_root,
        args.gt_file,
        args.result_dir,
    )
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
