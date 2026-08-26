"""使用 SAGE Agent 统一评测 AgentVista 动作与任务完成情况。"""

from __future__ import annotations

import json
from typing import Any

from SAGE.core.agent import Agent

from .config import EVALUATOR_CONFIG, EVALUATOR_LLM
from .prompts import EVALUATOR_INPUT_PROMPT, EVALUATOR_SYSTEM_PROMPT


def _parse_evaluation(
    response_text: str,
    prediction_count: int,
) -> dict[str, Any]:
    """校验每个实际工具调用是否都有唯一的成功判断。"""

    try:
        result = json.loads(response_text)
    except json.JSONDecodeError as exc:
        raise ValueError("评测智能体没有返回有效 JSON。") from exc

    if not isinstance(result, dict) or set(result) != {
        "action_judgments",
        "task_completed",
        "task_reason",
    }:
        raise ValueError("评测结果字段不完整。")
    if type(result["task_completed"]) is not bool:
        raise ValueError("task_completed 必须是布尔值。")
    if not isinstance(result["task_reason"], str) or not result[
        "task_reason"
    ].strip():
        raise ValueError("task_reason 不能为空。")

    judgments = result["action_judgments"]
    if not isinstance(judgments, list):
        raise ValueError("action_judgments 必须是数组。")

    seen_prediction_indices: set[int] = set()
    required_fields = {"prediction_index", "success", "reason"}
    for judgment in judgments:
        if not isinstance(judgment, dict) or set(judgment) != required_fields:
            raise ValueError("action_judgment 字段不完整。")

        prediction_index = judgment["prediction_index"]
        success = judgment["success"]
        reason = judgment["reason"]
        if type(success) is not bool:
            raise ValueError("success 必须是布尔值。")
        if not isinstance(reason, str) or not reason.strip():
            raise ValueError("action_judgment.reason 不能为空。")
        if type(prediction_index) is not int or not (
            0 <= prediction_index < prediction_count
        ):
            raise ValueError("prediction_index 必须指向实际工具调用。")
        if prediction_index in seen_prediction_indices:
            raise ValueError("实际工具调用不能被重复判断。")
        seen_prediction_indices.add(prediction_index)

    if seen_prediction_indices != set(range(prediction_count)):
        raise ValueError("action_judgments 没有逐一覆盖所有实际工具调用。")
    return result


class AgentVistaEvaluator(Agent):
    """独立判断关键动作和最终任务是否完成。"""

    def __init__(self) -> None:
        super().__init__(
            name="agentvista_evaluator",
            llm=EVALUATOR_LLM,
            system_prompt=EVALUATOR_SYSTEM_PROMPT,
            config=EVALUATOR_CONFIG,
        )

    def run(
        self,
        original_task: str,
        ground_truth_answer: Any,
        executed_tool_calls: list[dict[str, Any]],
        predicted_answer: str,
    ) -> dict[str, Any]:
        evaluator_input = EVALUATOR_INPUT_PROMPT.format(
            original_task=original_task,
            ground_truth_answer=json.dumps(
                ground_truth_answer,
                ensure_ascii=False,
                indent=2,
                default=str,
            ),
            executed_tool_calls=json.dumps(
                executed_tool_calls,
                ensure_ascii=False,
                indent=2,
                default=str,
            ),
            predicted_answer=predicted_answer,
        )

        self.clear_history()
        response = super().run(evaluator_input)
        return _parse_evaluation(
            response,
            len(executed_tool_calls),
        )
