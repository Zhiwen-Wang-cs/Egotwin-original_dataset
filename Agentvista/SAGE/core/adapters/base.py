"""大模型 Adapter 基础接口和公共能力校验。"""

from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Mapping, Sequence
from typing import Any

from ..config import EndpointConfig, GenerationConfig, OutputConfig
from ..exceptions import LLMConfigError
from ..profiles.base import ModelProfile
from ..response import LLMResponse


class BaseAdapter(ABC):
    """转换一个模型系列的请求和响应。"""

    def __init__(self, endpoint: EndpointConfig) -> None:
        self.endpoint = endpoint

    def validate(
        self,
        profile: ModelProfile,
        api_mode: str,
        messages: Sequence[Mapping[str, Any]],
        generation: GenerationConfig,
        output: OutputConfig,
        tools: Sequence[Mapping[str, Any]] | None = None,
    ) -> None:
        """根据所选模型 Profile 校验公共字段。"""

        if api_mode not in profile.supported_api_modes:
            raise LLMConfigError(
                f"{profile.name} does not support API mode {api_mode!r}."
            )
        if not messages:
            raise LLMConfigError("messages cannot be empty.")
        if generation.max_output_tokens is not None and api_mode not in profile.output_token_fields:
            raise LLMConfigError(
                f"{profile.name} has no output-token mapping for {api_mode!r}."
            )
        if generation.temperature is not None and not profile.supports_temperature:
            raise LLMConfigError(f"{profile.name} does not support temperature.")
        if generation.top_p is not None and not profile.supports_top_p:
            raise LLMConfigError(f"{profile.name} does not support top_p.")
        if generation.seed is not None and not profile.supports_seed:
            raise LLMConfigError(f"{profile.name} does not support seed.")
        if generation.thinking is not None and api_mode not in profile.thinking_styles:
            raise LLMConfigError(f"{profile.name} does not support thinking in {api_mode!r}.")
        if generation.thinking is False and generation.reasoning_effort is not None:
            raise LLMConfigError("reasoning_effort cannot be set when thinking is disabled.")
        if (
            generation.reasoning_effort is not None
            and generation.reasoning_effort not in profile.supported_reasoning_efforts
        ):
            raise LLMConfigError(
                f"{profile.name} does not support reasoning_effort "
                f"{generation.reasoning_effort!r}."
            )
        if output.format not in profile.supported_output_formats:
            raise LLMConfigError(
                f"{profile.name} does not support output format {output.format!r}."
            )
        if not profile.supports_image and _contains_image(messages):
            raise LLMConfigError(f"{profile.name} does not support image input.")
        if not profile.supports_video and _contains_video(messages):
            raise LLMConfigError(f"{profile.name} does not support video input.")
        if tools and api_mode not in profile.supported_tool_api_modes:
            raise LLMConfigError(
                f"{profile.name} does not support tools in {api_mode!r}."
            )

    @abstractmethod
    def build_request(
        self,
        model: str,
        api_mode: str,
        messages: Sequence[Mapping[str, Any]],
        generation: GenerationConfig,
        output: OutputConfig,
        profile: ModelProfile,
        tools: Sequence[Mapping[str, Any]] | None = None,
    ) -> dict[str, Any]:
        """构建发送给厂商 SDK 的请求参数。"""

    @abstractmethod
    def invoke(self, api_mode: str, request: dict[str, Any]) -> Any:
        """通过厂商 SDK 发送一次请求。"""

    @abstractmethod
    def parse_response(self, response: Any, api_mode: str) -> LLMResponse:
        """将厂商响应转换为统一格式。"""


def _contains_image(value: Any) -> bool:
    """判断嵌套消息中是否包含图片片段。"""

    if isinstance(value, Mapping):
        part_type = str(value.get("type", "")).lower()
        if part_type in {"image", "image_url", "input_image"} or "image_url" in value:
            return True
        return any(_contains_image(item) for item in value.values())
    if isinstance(value, (list, tuple)):
        return any(_contains_image(item) for item in value)
    return False


def _contains_video(value: Any) -> bool:
    """判断嵌套消息中是否包含视频片段。"""

    if isinstance(value, Mapping):
        part_type = str(value.get("type", "")).lower()
        if part_type in {"video", "video_url", "input_video"} or "video_url" in value:
            return True
        return any(_contains_video(item) for item in value.values())
    if isinstance(value, (list, tuple)):
        return any(_contains_video(item) for item in value)
    return False
