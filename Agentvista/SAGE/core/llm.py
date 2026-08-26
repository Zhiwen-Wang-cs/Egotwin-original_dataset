"""SAGE 大模型调用的统一入口。"""

from __future__ import annotations

import random
import time
from collections.abc import Mapping, Sequence
from typing import Any

from openai import (
    APIConnectionError,
    APIStatusError,
    APITimeoutError,
    AuthenticationError,
    PermissionDeniedError,
    RateLimitError,
)

from .adapters.registry import create_adapter
from .config import EndpointConfig, GenerationConfig, OutputConfig, RetryConfig
from .exceptions import (
    LLMAuthenticationError,
    LLMConfigError,
    LLMError,
    LLMRateLimitError,
    LLMRequestError,
    LLMTimeoutError,
)
from .profiles.base import ModelProfile
from .profiles.registry import PROFILE_REGISTRY
from .response import LLMResponse


class LLM:
    """通过模型 Profile 选择 Adapter 并调用模型。"""

    def __init__(
        self,
        endpoint: EndpointConfig,
        model: str,
        profile: ModelProfile | None = None,
        api_mode: str = "chat_completions",
        default_generation: GenerationConfig | None = None,
        default_output: OutputConfig | None = None,
        retry: RetryConfig | None = None,
    ) -> None:
        self.endpoint = endpoint
        self.model = model.strip()
        self.api_mode = api_mode.strip().lower()
        self.default_generation = default_generation or GenerationConfig()
        self.default_output = default_output or OutputConfig()
        self.retry = retry or RetryConfig()

        if not self.model:
            raise LLMConfigError("model cannot be empty.")
        self.profile = profile or PROFILE_REGISTRY.get(self.model)
        if self.profile is None:
            raise LLMConfigError(
                f"No profile registered for model {self.model!r}; "
                "pass profile explicitly or add it to PROFILE_REGISTRY."
            )
        if self.api_mode not in self.profile.supported_api_modes:
            raise LLMConfigError(
                f"{self.profile.name} does not support API mode {self.api_mode!r}."
            )
        self.adapter = create_adapter(self.profile.adapter, endpoint)

    def complete(
        self,
        messages: Sequence[Mapping[str, Any]],
        generation: GenerationConfig | None = None,
        output: OutputConfig | None = None,
        retry: RetryConfig | None = None,
        tools: Sequence[Mapping[str, Any]] | None = None,
    ) -> LLMResponse:
        """使用默认配置和可选的本次覆盖配置调用模型。"""

        effective_generation = self.default_generation.merged_with(generation)
        effective_output = output or self.default_output
        effective_retry = retry or self.retry
        request = self.adapter.build_request(
            model=self.model,
            api_mode=self.api_mode,
            messages=messages,
            generation=effective_generation,
            output=effective_output,
            profile=self.profile,
            tools=tools,
        )

        for attempt in range(effective_retry.max_attempts):
            try:
                raw_response = self.adapter.invoke(self.api_mode, request)
            except LLMError:
                raise
            except Exception as exc:
                error, retryable = _normalize_error(exc)
                is_last_attempt = attempt + 1 >= effective_retry.max_attempts
                if not retryable or is_last_attempt:
                    raise error from exc
                time.sleep(_retry_delay(effective_retry, attempt))
                continue

            try:
                return self.adapter.parse_response(raw_response, self.api_mode)
            except LLMError:
                raise
            except Exception as exc:
                raise LLMRequestError(f"Failed to parse model response: {exc}") from exc

        raise LLMRequestError("Model request failed without returning a response.")


def _retry_delay(config: RetryConfig, failure_index: int) -> float:
    delay = min(
        config.max_delay,
        config.initial_delay * (config.multiplier**failure_index),
    )
    if config.jitter and delay < config.max_delay:
        delay = min(config.max_delay, delay + random.uniform(0, 1))
    return delay


def _normalize_error(exc: Exception) -> tuple[LLMError, bool]:
    """转换 OpenAI SDK 异常，并标记可以重试的临时错误。"""

    if isinstance(exc, (APITimeoutError, TimeoutError)):
        return LLMTimeoutError(str(exc)), True
    if isinstance(exc, RateLimitError):
        return LLMRateLimitError(str(exc)), True
    if isinstance(exc, (AuthenticationError, PermissionDeniedError)):
        return LLMAuthenticationError(str(exc)), False
    if isinstance(exc, (APIConnectionError, ConnectionError)):
        return LLMRequestError(str(exc)), True
    if isinstance(exc, APIStatusError):
        status_code = exc.status_code
        if status_code in {401, 403}:
            return LLMAuthenticationError(str(exc)), False
        if status_code == 429:
            return LLMRateLimitError(str(exc)), True
        return LLMRequestError(str(exc)), status_code == 408 or status_code >= 500
    return LLMRequestError(str(exc)), False
