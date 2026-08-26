"""采集智能体在环境中执行任务的完整轨迹。"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from .data.base import AgentTask, AgentTrajectory, TrajectoryStep
from .environments.base import BaseAgentEnvironment


PolicyFunction = Callable[
    [dict[str, Any]],
    dict[str, Any],
]


def collect_trajectory(
    trajectory_id: str,
    task: AgentTask,
    environment: BaseAgentEnvironment,
    policy: PolicyFunction,
    tool_definitions: list[dict[str, Any]],
) -> AgentTrajectory:
    """让策略在环境中逐步执行任务，并保存尚未评分的完整轨迹。"""

    if task.max_steps < 1:
        raise ValueError("任务的max_steps必须大于0")

    observation = environment.reset(task)
    steps = []
    history = []
    step_rewards = []
    terminated = False

    for step_index in range(task.max_steps):
        policy_input = {
            "instruction": task.instruction,
            "domain": task.domain,
            "toolset_id": task.toolset_id,
            "tools": tool_definitions,
            "history": list(history),
            "observation": observation,
        }

        action = policy(policy_input)
        step_result = environment.step(action)

        steps.append(TrajectoryStep(
            step_index=step_index,
            observation=observation,
            action=action,
            result=step_result.result,
            reward=step_result.reward,
            done=step_result.done,
            metadata=step_result.metadata,
        ))

        history.append({
            "observation": observation,
            "action": action,
            "result": step_result.result,
        })

        observation = step_result.observation

        if step_result.reward is not None:
            step_rewards.append(step_result.reward)

        if step_result.done:
            terminated = True
            break

    return AgentTrajectory(
        trajectory_id=trajectory_id,
        task=task,
        steps=steps,
        success=None,
        total_reward=sum(step_rewards) if step_rewards else None,
        metadata={
            "final_observation": observation,
            "terminated": terminated,
            "truncated": not terminated,
        },
    )
