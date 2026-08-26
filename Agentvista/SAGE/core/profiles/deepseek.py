"""EgoLink 所需的 DeepSeek Profile。"""

from .base import ModelProfile


DEEPSEEK_V4_PRO_PROFILE = ModelProfile(
    name="deepseek-v4-pro",  # EgoLink 使用的推理模型路由。
    adapter="deepseek",  # 处理 DeepSeek extra_body 字段的 Adapter。
    supported_api_modes={"chat_completions"},  # EgoLink 当前使用的调用模式。
    output_token_fields={"chat_completions": "max_tokens"},
    thinking_styles={"chat_completions": "extra_body.thinking.type"},
    supported_reasoning_efforts={"low", "medium", "high"},
    supported_output_formats={"text"},
    supports_temperature=True,
    supports_top_p=True,
    supports_seed=False,
    supports_image=False,
    supports_video=False,
    supported_tool_api_modes=set(),  # 当前未验证工具调用。
)
