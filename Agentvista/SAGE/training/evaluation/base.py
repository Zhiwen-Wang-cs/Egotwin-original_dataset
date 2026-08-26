"""定义智能体轨迹共用的评估结果和评估接口。"""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any

from ..data.base import AgentTrajectory


@dataclass
class EvaluationResult:
    """保存一条轨迹的成功状态、评估指标和判断依据。"""

    success: bool
    # 最终任务是否成功。

    metrics: dict[str, float | bool]
    # 各项评估指标，例如 AMS、TCR 和 Tool Success。

    details: dict[str, Any] = field(default_factory=dict)
    # 错误步骤和数据库差异等辅助信息。


class BaseTrajectoryEvaluator(ABC):
    """规定不同任务必须提供的轨迹评估方式。"""

    @abstractmethod
    def evaluate(
        self,
        trajectory: AgentTrajectory,
    ) -> EvaluationResult:
        """检查一条完整轨迹是否正确完成任务。"""
