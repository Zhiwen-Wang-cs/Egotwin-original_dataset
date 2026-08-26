"""把优劣轨迹转换为统一偏好训练样本。"""

from __future__ import annotations

from typing import Any

from .base import AgentTrajectory, PreferencePair


def _trajectory_content(
    trajectory: AgentTrajectory,
) -> list[dict[str, Any]]:
    """提取用于比较的观察、动作和工具结果，不包含奖励与成功标签。"""

    return [
        {
            "observation": step.observation,
            "action": step.action,
            "result": step.result,
        }
        for step in trajectory.steps
    ]


def preference_pair_to_sample(
    preference: PreferencePair,
    tool_definitions: list[dict[str, Any]],
) -> dict[str, Any]:
    """将同一任务的较好和较差轨迹整理成一条偏好样本。"""

    if preference.chosen.task != preference.rejected.task:
        raise ValueError("偏好比较的两条轨迹必须来自同一任务")

    if preference.chosen.trajectory_id == preference.rejected.trajectory_id:
        raise ValueError("偏好比较需要两条不同的轨迹")

    task = preference.chosen.task

    return {
        "sample_id": preference.pair_id,
        "input": {
            "instruction": task.instruction,
            "domain": task.domain,
            "toolset_id": task.toolset_id,
            "tools": tool_definitions,
        },
        "chosen": _trajectory_content(preference.chosen),
        "rejected": _trajectory_content(preference.rejected),
        "metadata": {
            "task_id": task.task_id,
            "chosen_trajectory_id": preference.chosen.trajectory_id,
            "rejected_trajectory_id": preference.rejected.trajectory_id,
            "reason": preference.reason,
            "preference": preference.metadata,
        },
    }
