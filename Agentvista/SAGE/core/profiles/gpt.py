"""EgoLink 所需的 GPT Profile。"""

from .base import ModelProfile


GPT_55_PROFILE = ModelProfile(
    name="gpt-5.5",  # 此 Profile 描述的具体模型版本。
    adapter="gpt",  # 实现 GPT 参数映射的 Adapter。
    supported_api_modes={"chat_completions", "responses"},  # 可用的 SDK 接口。
    output_token_fields={
        "chat_completions": "max_tokens",
        "responses": "max_output_tokens",
    },  # 公共 max_output_tokens 到真实请求字段的映射。
    thinking_styles={
        "chat_completions": "reasoning_effort",
        "responses": "reasoning.effort",
    },  # 每种 API 模式表示思考强度的方式。
    supported_reasoning_efforts={
        "none",
        "minimal",
        "low",
        "medium",
        "high",
        "xhigh",
    },  # EgoLink 当前 VAPI 路由接受的取值。
    supported_output_formats={"text", "json_object", "json_schema"},
    supports_temperature=True,  # VAPI 路由接受 temperature。
    supports_top_p=True,  # VAPI 路由接受 top_p。
    supports_seed=True,  # EgoLink 的 GPT 视觉调用当前会发送 seed。
    supports_image=True,  # EgoLink 会发送 image_url 消息片段。
    supports_video=False,  # 当前接口未验证原生视频输入。
    supported_tool_api_modes={"chat_completions"},  # 当前验证工具调用的接口。
)


GPT_56_SOL_PROFILE = ModelProfile(
    name="gpt-5.6-sol",  # 帧审核和视觉定位使用的模型。
    adapter="gpt",  # 复用 GPT 参数映射。
    supported_api_modes={"chat_completions"},  # EgoLink 当前使用的调用模式。
    output_token_fields={"chat_completions": "max_tokens"},
    thinking_styles={"chat_completions": "reasoning_effort"},
    supported_reasoning_efforts={
        "none",
        "minimal",
        "low",
        "medium",
        "high",
        "xhigh",
    },
    supported_output_formats={"text", "json_object", "json_schema"},
    supports_temperature=True,
    supports_top_p=True,
    supports_seed=True,
    supports_image=True,
    supports_video=False,
    supported_tool_api_modes=set(),  # 当前未验证工具调用。
)
