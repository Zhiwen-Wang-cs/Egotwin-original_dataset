"""定义智能体训练环境共用的交互接口。"""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any

from ..data.base import AgentTask


@dataclass
class EnvironmentStepResult:
    """保存环境执行一次动作后的变化。"""

    observation: dict[str, Any]
    # 下一轮提供给智能体的信息，不一定是新的视觉结果。

    result: Any
    # 工具或环境执行动作后的原始返回值。

    reward: float | None = None
    # 当前动作的奖励；尚未评分时为 None。

    done: bool = False
    # 当前任务是否已经结束。

    metadata: dict[str, Any] = field(default_factory=dict)
    # 截图路径、数据库变化等附加信息。


class BaseAgentEnvironment(ABC):
    """规定不同训练环境必须提供的交互方式。"""

    @abstractmethod
    def reset(self, task: AgentTask) -> dict[str, Any]:
        """恢复任务初始状态并返回第一次观察。"""

    @abstractmethod
    def step(
        self,
        action: dict[str, Any],
    ) -> EnvironmentStepResult:
        """执行一次动作并返回环境变化。"""


# 使用示例：模拟查询红酒价格的环境。
# class ExampleRetailEnvironment(BaseAgentEnvironment):
#
#     def reset(self, task: AgentTask) -> dict[str, Any]:
#         # 实际环境会在这里恢复数据库，并分析一次视频。
#         return {
#             "visual_fact": "用户指向第三瓶红酒",
#             "cart": [],
#         }
#
#     def step(
#         self,
#         action: dict[str, Any],
#     ) -> EnvironmentStepResult:
#         # 这里用固定结果模拟 get_price 工具。
#         return EnvironmentStepResult(
#             observation={
#                 "target_product": "A红酒",
#                 "cart": [],
#             },
#             result={
#                 "product_name": "A红酒",
#                 "price": 139,
#             },
#             reward=0.2,
#             done=False,
#             metadata={"tool_name": action["tool_name"]},
#         )
#
#
# environment = ExampleRetailEnvironment()
#
# first_observation = environment.reset(task)
# # 首次观察：用户指向第三瓶红酒，购物车为空。
#
# step_result = environment.step({
#     "tool_name": "get_price",
#     "arguments": {"product_name": "A红酒"},
# })
# # 执行结果：A红酒价格为 139 元。
# # done=False：还需要比较商品并加入购物车。
