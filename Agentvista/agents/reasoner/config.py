"""AgentVista 工具调用使用的本地 SAGE 模型配置。"""

from __future__ import annotations

import os

from SAGE.core.config import EndpointConfig, GenerationConfig, RetryConfig
from SAGE.core.llm import LLM
from SAGE.core.profiles.base import ModelProfile


def _reasoning_base_url() -> str:
    """读取推理端点并统一转换为 OpenAI 基础地址。"""

    value = os.environ.get("REASONING_END_POINT") or os.environ.get("XYW_API_URL")
    if not value:
        raise ValueError("REASONING_END_POINT or XYW_API_URL must be set.")
    value = value.rstrip("/")
    suffix = "/chat/completions"
    return value[: -len(suffix)] if value.endswith(suffix) else value


def _reasoning_api_key() -> str:
    """优先读取原始 AgentVista 使用的推理密钥。"""

    value = os.environ.get("REASONING_API_KEY") or os.environ.get("XYW_API_KEY")
    if not value:
        raise ValueError("REASONING_API_KEY or XYW_API_KEY must be set.")
    return value


def create_reasoning_llm(
    model: str | None = None,
    max_output_tokens: int = 8192,
    temperature: float = 0.0,
    top_p: float = 1.0,
) -> LLM:
    """创建支持工具调用的本地模型配置，不修改公共 SAGE 配置。"""

    model = (model or os.environ.get("REASONING_MODEL_NAME") or "").strip()
    if not model:
        raise ValueError("REASONING_MODEL_NAME must be set.")

    profile = ModelProfile(
        name=f"agentvista-{model}",
        adapter="qwen",
        supported_api_modes={"chat_completions"},
        output_token_fields={"chat_completions": "max_tokens"},
        thinking_styles={"chat_completions": "reasoning_effort"},
        supported_reasoning_efforts={
            "none", "minimal", "low", "medium", "high", "xhigh"
        },
        supported_output_formats={"text"},
        supports_temperature=True,
        supports_top_p=True,
        supports_seed=True,
        supports_image=True,
        supports_video=False,
        supported_tool_api_modes={"chat_completions"},
    )
    endpoint = EndpointConfig(
        name="agentvista_reasoning",
        base_url=_reasoning_base_url(),
        api_key=_reasoning_api_key(),
        protocol="openai_compatible",
        timeout=120,
    )
    return LLM(
        endpoint=endpoint,
        model=model,
        profile=profile,
        api_mode="chat_completions",
        default_generation=GenerationConfig(
            max_output_tokens=max_output_tokens,
            temperature=temperature,
            top_p=top_p,
            thinking=False,
        ),
        retry=RetryConfig(
            max_attempts=20,
            initial_delay=10,
            max_delay=60,
        ),
    )
