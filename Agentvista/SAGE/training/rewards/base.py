"""定义智能体训练共用的奖励函数接口。"""

from abc import ABC, abstractmethod

from ..data.base import AgentTrajectory


class BaseRewardFunction(ABC):
    """规定奖励函数必须提供的轨迹评分方式。"""

    @abstractmethod
    def score(self, trajectory: AgentTrajectory) -> float:
        """评价一条完整轨迹并返回奖励分数。"""


class TaskSuccessReward(BaseRewardFunction):
    """根据任务最终是否成功返回奖励。"""

    def score(self, trajectory: AgentTrajectory) -> float:
        """成功返回 1.0，失败返回 0.0。"""

        if trajectory.success is None:
            raise ValueError("轨迹尚未判断是否成功")

        return 1.0 if trajectory.success else 0.0


# 使用示例：
# reward_function = TaskSuccessReward()
# reward = reward_function.score(successful_trajectory)
# reward == 1.0
