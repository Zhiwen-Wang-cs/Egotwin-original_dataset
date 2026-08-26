"""模型能力 Profile。"""

from dataclasses import dataclass, field


@dataclass
class ModelProfile:
    """描述一个模型版本的能力和接口字段差异。"""

    name: str  # Profile 的标准名称，与网关中的模型路由别名相互独立。
    adapter: str  # 负责转换请求和响应的 Adapter 名称。
    supported_api_modes: set[str]  # 支持 chat_completions 和/或 responses。
    output_token_fields: dict[str, str]  # API 模式到输出 Token 请求字段的映射。
    thinking_styles: dict[str, str]  # API 模式到思考参数格式的映射。
    supported_reasoning_efforts: set[str]  # 允许的思考强度。
    supported_output_formats: set[str]  # 支持 text、json_object 和/或 json_schema。
    supports_temperature: bool  # 是否允许发送 temperature。
    supports_top_p: bool  # 是否允许发送 top_p。
    supports_seed: bool  # 是否允许发送 seed。
    supports_image: bool  # 模型是否允许图片输入，与图片来源格式无关。
    supports_video: bool  # 模型是否允许原生视频输入。
    supported_tool_api_modes: set[str] = field(default_factory=set)  # 支持工具调用的API模式。
