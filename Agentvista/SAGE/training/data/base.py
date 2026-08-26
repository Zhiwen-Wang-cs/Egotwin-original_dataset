"""定义智能体训练共用的任务、步骤、轨迹和偏好数据。"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any


@dataclass
class AgentTask:
    """描述智能体需要完成的一项任务。"""

    task_id: str
    # 任务唯一标识。

    domain: str
    # 任务领域，例如 gui 或 ego。

    instruction: str
    # 用户希望智能体完成的任务。

    environment_id: str
    # 执行任务所需的环境标识。

    toolset_id: str
    # 当前任务允许使用的工具集标识。

    initial_state: dict[str, Any]
    # 环境重置时使用的初始状态。

    success_criteria: dict[str, Any]
    # 判断任务是否成功的条件。

    max_steps: int
    # 任务最多允许执行的步数。

    metadata: dict[str, Any] = field(default_factory=dict)
    # 数据来源等附加信息。

    def to_dict(self) -> dict[str, Any]:
        """转换成适合保存的字典。"""

        return asdict(self)


# AgentTask 使用示例：描述一项 EgoBench 零售任务及其成功条件。
# task = AgentTask(
#     task_id="egobench_retail_001",
#     # 这条任务的唯一编号。
#
#     domain="ego",
#     # 这是第一视角任务。
#
#     instruction=(
#         "识别我刚才指向的第三瓶红酒，查询价格，"
#         "并把同产地且价格更低的最便宜红酒加入购物车。"
#     ),
#     # 模型实际收到的任务要求。
#
#     environment_id="retail_1",
#     # 使用 retail_1 对应的商品数据库和视频环境。
#
#     toolset_id="ego_retail",
#     # 可以使用视觉识别、商品查询和购物车工具。
#
#     initial_state={
#         "video_path": "videos/retail1.mp4",
#         "database_snapshot": "retail1_initial.json",
#         "user_id": "alice_wong_456",
#     },
#     # 每次训练开始时恢复相同的视频、数据库和用户状态。
#
#     success_criteria={
#         "required_tool_calls": [
#             "get_price",
#             "add_to_cart",
#         ],
#         "expected_cart": [
#             {
#                 "product_name": "crystal visteux bordeaux",
#                 "quantity": 1,
#             }
#         ],
#     },
#     # 奖励系统使用这些条件检查任务是否完成。
#
#     max_steps=20,
#     # 超过 20 次工具调用仍未完成就终止。
#
#     metadata={
#         "dataset": "EgoBench",
#         "scenario": "retail",
#         "difficulty": "hard",
#     },
#     # 这些信息用于统计和追踪数据来源。
# )


@dataclass
class TrajectoryStep:
    """记录智能体轨迹中的一次观察、行动和结果。"""

    step_index: int
    # 当前步骤在轨迹中的顺序。

    observation: dict[str, Any]
    # 执行前看到的视觉事实、消息、记忆和工具结果。

    action: dict[str, Any]
    # 智能体选择的工具名称和参数。

    result: Any
    # 工具或环境执行行动后返回的结果。

    reward: float | None = None
    # 当前步骤获得的奖励；SFT 数据可以不填写。

    done: bool = False
    # 执行当前步骤后任务是否结束。

    metadata: dict[str, Any] = field(default_factory=dict)
    # 截图路径、视频帧和 Anchor 等附加信息。

    def to_dict(self) -> dict[str, Any]:
        """转换成适合保存的字典。"""

        return asdict(self)


# TrajectoryStep 使用示例：记录查询目标红酒价格的一步。
# price_query_step = TrajectoryStep(
#     step_index=1,
#     # 这是完整执行过程中的第二步。
#
#     observation={
#         "target_product": "chateau margaux 2015",
#         "visual_evidence": "用户指向货架上的第三瓶红酒",
#     },
#     # 执行前已经通过视觉工具确认了目标商品。
#
#     action={
#         "tool_name": "get_price",
#         "arguments": {"product_name": "chateau margaux 2015"},
#     },
#     # 模型决定调用价格查询工具及其参数。
#
#     result={
#         "product_name": "chateau margaux 2015",
#         "price": 120.0,
#         "origin": "bordeaux",
#     },
#     # 工具返回目标红酒的价格和产地。
#
#     reward=0.2,
#     # 价格查询正确，因此获得步骤奖励。
#
#     done=False,
#     # 还没有把符合要求的商品加入购物车，任务尚未结束。
#
#     metadata={"frame_id": "frame_0032"},
#     # 记录本次判断所依据的视频帧。
# )
#
# 多个 TrajectoryStep 连起来就是一条完整执行轨迹。例如任务是
# “把最便宜的红酒加入购物车”：
#
# TrajectoryStep 0
# 观察：用户指着第三瓶酒。
# 动作：调用视觉识别工具。
# 结果：识别为 A 红酒。
#
# TrajectoryStep 1
# 观察：目标是 A 红酒。
# 动作：调用 get_price。
# 结果：价格为 139 元。
#
# TrajectoryStep 2
# 观察：已经获得候选商品价格。
# 动作：调用 add_to_cart。
# 结果：添加成功。


@dataclass
class AgentTrajectory:
    """保存智能体完成一项任务的完整执行过程。"""

    trajectory_id: str
    # 一次完整执行的唯一标识。

    task: AgentTask
    # 这条轨迹正在完成的任务。

    steps: list[TrajectoryStep]
    # 按执行顺序保存的全部步骤。

    success: bool | None = None
    # 最终任务是否成功。

    total_reward: float | None = None
    # 整条轨迹的累计奖励。

    metadata: dict[str, Any] = field(default_factory=dict)
    # 模型版本和数据来源等附加信息。

    def to_dict(self) -> dict[str, Any]:
        """转换成适合保存的字典。"""

        return asdict(self)


# AgentTrajectory 使用示例：先为每一步命名，再组成完整轨迹。
# visual_step = TrajectoryStep(
#     step_index=0,
#     observation={"video_path": "videos/retail1.mp4"},
#     action={
#         "tool_name": "recognize_target",
#         "arguments": {"position": "third_bottle"},
#     },
#     result={"product_name": "chateau margaux 2015"},
#     reward=0.2,
# )
#
# product_search_step = TrajectoryStep(
#     step_index=2,
#     observation={
#         "target_origin": "bordeaux",
#         "target_price": 120.0,
#     },
#     action={
#         "tool_name": "search_products",
#         "arguments": {
#             "origin": "bordeaux",
#             "max_price": 119.99,
#             "sort_by": "price_ascending",
#         },
#     },
#     result={
#         "product_name": "crystal visteux bordeaux",
#         "price": 89.0,
#     },
#     reward=0.2,
# )
#
# add_to_cart_step = TrajectoryStep(
#     step_index=3,
#     observation={"selected_product": "crystal visteux bordeaux"},
#     action={
#         "tool_name": "add_to_cart",
#         "arguments": {
#             "product_name": "crystal visteux bordeaux",
#             "quantity": 1,
#         },
#     },
#     result={"added": True},
#     reward=0.4,
#     done=True,
# )
#
# successful_trajectory = AgentTrajectory(
#     trajectory_id="egobench_retail_001_success",
#     # 这次完整执行的唯一编号。
#
#     task=task,
#     # 使用前面定义的红酒购物任务。
#
#     steps=[
#         visual_step,
#         price_query_step,
#         product_search_step,
#         add_to_cart_step,
#     ],
#     # 依次记录目标识别、价格查询、商品搜索和加入购物车。
#
#     success=True,
#     # 最终购物车满足任务成功条件。
#
#     total_reward=1.0,
#     # 保存全部步骤和最终成功奖励的总和。
#
#     metadata={"model": "sage-small-sft"},
#     # 记录生成这条轨迹的模型版本。
# )


@dataclass
class PreferencePair:
    """保存同一任务中较好和较差的两条执行轨迹。"""

    pair_id: str
    # 偏好样本唯一标识。

    chosen: AgentTrajectory
    # 较好的执行轨迹。

    rejected: AgentTrajectory
    # 较差的执行轨迹。

    reason: str = ""
    # chosen 优于 rejected 的原因。

    metadata: dict[str, Any] = field(default_factory=dict)
    # 评分来源和人工标注等附加信息。

    def to_dict(self) -> dict[str, Any]:
        """转换成适合保存的字典。"""

        return asdict(self)


# PreferencePair 使用示例：比较正确和错误的红酒购物轨迹。
# failed_trajectory = AgentTrajectory(
#     trajectory_id="egobench_retail_001_failed",
#     task=task,
#     steps=[
#         TrajectoryStep(
#             step_index=0,
#             observation={"video_path": "videos/retail1.mp4"},
#             action={
#                 "tool_name": "add_to_cart",
#                 "arguments": {
#                     "product_name": "chateau margaux 2015",
#                     "quantity": 1,
#                 },
#             },
#             result={"added": True},
#             reward=0.2,
#             done=True,
#         )
#     ],
#     success=False,
#     total_reward=0.2,
# )
#
# preference = PreferencePair(
#     pair_id="retail_001_pair_01",
#     # 这组偏好样本的唯一编号。
#
#     chosen=successful_trajectory,
#     # 正确完成任务的轨迹。
#
#     rejected=failed_trajectory,
#     # 没有正确完成任务的轨迹。
#
#     reason=(
#         "chosen 正确筛选并添加了最便宜的商品，"
#         "rejected 跳过了筛选步骤。"
#     ),
#     # 说明为什么训练时应偏好 chosen。
#
#     metadata={
#         "source": "automatic_verifier",
#         "chosen_reward": 1.0,
#         "rejected_reward": 0.2,
#     },
#     # 记录偏好来源和两条轨迹的奖励。
# )
