"""把成功的智能体轨迹转换为统一SFT样本。"""

from __future__ import annotations

from typing import Any

from .base import AgentTrajectory


def trajectory_to_sft_samples(
    trajectory: AgentTrajectory,
    tool_definitions: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """将成功的完整执行过程拆成多条SFT样本，每条样本学习当前应执行的动作。"""

    if trajectory.success is not True:
        raise ValueError("SFT只接受已经确认成功的轨迹")

    samples = []
    history = []

    for step in trajectory.steps:
        samples.append({
            "sample_id": (
                f"{trajectory.trajectory_id}_step_{step.step_index}"
            ),
            "input": {
                "instruction": trajectory.task.instruction,
                "domain": trajectory.task.domain,
                "toolset_id": trajectory.task.toolset_id,
                "tools": tool_definitions,
                "history": list(history),
                "observation": step.observation,
            },
            "target": {
                "action": step.action,
            },
            "metadata": {
                "task_id": trajectory.task.task_id,
                "trajectory": trajectory.metadata,
                "step": step.metadata,
            },
        })

        history.append({
            "observation": step.observation,
            "action": step.action,
            "result": step.result,
        })

    return samples
