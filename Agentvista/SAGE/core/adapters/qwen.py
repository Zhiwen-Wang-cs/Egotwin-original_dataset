"""Qwen 请求 Adapter。"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

from .openai_compatible import OpenAICompatibleAdapter
from ..config import GenerationConfig, OutputConfig
from ..profiles.base import ModelProfile


class QwenAdapter(OpenAICompatibleAdapter):
    """将公共思考开关映射为 Qwen 的 extra_body 字段。"""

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
        if generation.thinking is not None:
            request["extra_body"] = {"enable_thinking": generation.thinking}
        self._merge_adapter_options(request, generation.adapter_options)
        return request
