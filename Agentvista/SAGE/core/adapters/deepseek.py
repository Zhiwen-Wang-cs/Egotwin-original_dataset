"""DeepSeek 请求 Adapter。"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

from .openai_compatible import OpenAICompatibleAdapter
from ..config import GenerationConfig, OutputConfig
from ..profiles.base import ModelProfile


class DeepSeekAdapter(OpenAICompatibleAdapter):
    """将公共思考配置映射为 DeepSeek 的 extra_body 字段。"""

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
        request = self._build_common_request(
            model, api_mode, messages, generation, output, profile, tools
        )
        extra_body: dict[str, Any] = {}
        if generation.thinking is not None:
            extra_body["thinking"] = {
                "type": "enabled" if generation.thinking else "disabled"
            }
        if generation.reasoning_effort is not None:
            extra_body["reasoning_effort"] = generation.reasoning_effort
        if extra_body:
            request["extra_body"] = extra_body
        request["stream"] = False
        self._merge_adapter_options(request, generation.adapter_options)
        return request
