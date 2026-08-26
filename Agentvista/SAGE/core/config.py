"""与模型厂商无关的调用配置。"""

from __future__ import annotations

from dataclasses import dataclass, field, fields
from typing import Any

from .exceptions import LLMConfigError


@dataclass
class EndpointConfig:
    """一个模型网关的连接信息。"""

    name: str  # 网关名称，例如 ``vapi``。
    base_url: str  # 网关 API 的基础地址。
    api_key: str = field(repr=False)  # 访问密钥，不在 repr 中显示。
    protocol: str = "openai_compatible"  # 网关使用的请求协议。
    timeout: float = 60.0  # 每次请求的超时时间，单位为秒。
    headers: dict[str, str] = field(default_factory=dict)  # 额外 HTTP 请求头。

    def __post_init__(self) -> None:
        self.name = self.name.strip()
        self.base_url = self.base_url.strip().rstrip("/")
        self.protocol = self.protocol.strip().lower()
        if not self.name or not self.base_url or not self.api_key or not self.protocol:
            raise LLMConfigError("Endpoint name, base_url, api_key, and protocol are required.")
        if self.timeout <= 0:
            raise LLMConfigError("Endpoint timeout must be greater than zero.")
        self.headers = dict(self.headers)


@dataclass
class GenerationConfig:
    """框架统一理解的生成参数。"""

    max_output_tokens: int | None = None  # 最大输出 Token 数。
    temperature: float | None = None  # 采样随机性。
    top_p: float | None = None  # 核采样的概率质量。
    seed: int | None = None  # 尽力保证可复现的随机种子。
    stop: list[str] | None = None  # 触发停止生成的字符串。
    thinking: bool | None = None  # 是否启用思考模式。
    reasoning_effort: str | None = None  # 请求的思考强度。
    adapter_options: dict[str, Any] = field(default_factory=dict)  # 模型专属参数。

    def __post_init__(self) -> None:
        if self.max_output_tokens is not None and self.max_output_tokens <= 0:
            raise LLMConfigError("max_output_tokens must be greater than zero.")
        if self.top_p is not None and not 0 <= self.top_p <= 1:
            raise LLMConfigError("top_p must be between 0 and 1.")
        if self.stop is not None and (
            not isinstance(self.stop, list)
            or not all(isinstance(item, str) for item in self.stop)
        ):
            raise LLMConfigError("stop must be a list of strings.")
        if self.reasoning_effort is not None:
            self.reasoning_effort = self.reasoning_effort.strip().lower()
            if not self.reasoning_effort:
                raise LLMConfigError("reasoning_effort cannot be empty.")
        self.adapter_options = dict(self.adapter_options)

    def merged_with(self, override: GenerationConfig | None) -> GenerationConfig:
        """使用本次调用中非 None 的字段覆盖默认配置。"""

        if override is None:
            return GenerationConfig(**self.__dict__)

        values: dict[str, Any] = {}
        for item in fields(self):
            default_value = getattr(self, item.name)
            override_value = getattr(override, item.name)
            values[item.name] = default_value if override_value is None else override_value
        values["adapter_options"] = {
            **self.adapter_options,
            **override.adapter_options,
        }
        return GenerationConfig(**values)


@dataclass
class OutputConfig:
    """期望的模型输出格式。"""

    format: str = "text"  # 可选 text、json_object 或 json_schema。
    schema: dict[str, Any] | None = None  # 使用 json_schema 时必须提供。

    def __post_init__(self) -> None:
        self.format = self.format.strip().lower()
        if self.format not in {"text", "json_object", "json_schema"}:
            raise LLMConfigError("Output format must be text, json_object, or json_schema.")
        if self.format == "json_schema" and not self.schema:
            raise LLMConfigError("json_schema output requires a schema.")


@dataclass
class AgentConfig:
    """单个智能体调用模型时使用的配置。"""

    generation: GenerationConfig | None = None  # 覆盖 LLM 的默认生成配置。
    output: OutputConfig | None = None  # 覆盖 LLM 的默认输出配置。


@dataclass
class RetryConfig:
    """临时错误使用的指数退避重试配置。"""

    max_attempts: int = 3  # 总尝试次数，包含第一次请求。
    initial_delay: float = 1.0  # 第一次重试前的等待时间。
    multiplier: float = 2.0  # 每次失败后的等待时间倍数。
    max_delay: float = 30.0  # 单次重试前允许的最长等待时间。
    jitter: bool = True  # 是否加入少量随机等待时间。

    def __post_init__(self) -> None:
        if self.max_attempts < 1:
            raise LLMConfigError("max_attempts must be at least 1.")
        if self.initial_delay < 0 or self.max_delay < 0:
            raise LLMConfigError("Retry delays cannot be negative.")
        if self.multiplier < 1:
            raise LLMConfigError("Retry multiplier must be at least 1.")
