"""EgoLink 所需的 Qwen Profile。"""

from .base import ModelProfile


QWEN_35_397B_PROFILE = ModelProfile(
    name="Qwen/Qwen3.5-397B-A17B",  # 主管和模拟用户使用的模型。
    adapter="qwen",  # 处理 enable_thinking 的 Adapter。
    supported_api_modes={"chat_completions"},  # EgoLink 当前使用的调用模式。
    output_token_fields={"chat_completions": "max_tokens"},
    thinking_styles={"chat_completions": "extra_body.enable_thinking"},
    supported_reasoning_efforts=set(),  # 该模型使用思考开关，不使用强度等级。
    supported_output_formats={"text"},  # EgoLink 从普通文本中解析 JSON。
    supports_temperature=True,
    supports_top_p=True,
    supports_seed=False,
    supports_image=True,  # Qwen3.5 接受 image_url 消息片段。
    supports_video=True,  # Qwen3.5 接受 video_url 消息片段。
    supported_tool_api_modes=set(),  # 当前未验证工具调用。
)


QWEN_VL_MAX_PROFILE = ModelProfile(
    name="qwen-vl-max",  # 视觉框定位使用的备用模型。
    adapter="qwen",  # 处理 enable_thinking 的 Adapter。
    supported_api_modes={"chat_completions"},
    output_token_fields={"chat_completions": "max_tokens"},
    thinking_styles={"chat_completions": "extra_body.enable_thinking"},
    supported_reasoning_efforts=set(),
    supported_output_formats={"text"},
    supports_temperature=True,
    supports_top_p=True,
    supports_seed=True,
    supports_image=True,  # 接受 image_url 消息片段。
    supports_video=True,  # 接受 video_url 消息片段。
    supported_tool_api_modes=set(),  # 当前未验证工具调用。
)
