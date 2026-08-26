"""GPT 请求 Adapter。"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

from .openai_compatible import OpenAICompatibleAdapter
from ..config import GenerationConfig, OutputConfig
from ..profiles.base import ModelProfile


class GPTAdapter(OpenAICompatibleAdapter):
    """将公共思考配置映射为 GPT 接口字段。"""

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
        if generation.reasoning_effort is not None:
            if api_mode == "chat_completions":
                request["reasoning_effort"] = generation.reasoning_effort
            else:
                request["reasoning"] = {"effort": generation.reasoning_effort}
        self._merge_adapter_options(request, generation.adapter_options)
        return request
