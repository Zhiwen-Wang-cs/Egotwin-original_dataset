"""OpenAI 兼容接口共用的客户端、请求字段和响应解析。"""

from __future__ import annotations

import json
from collections.abc import Mapping, Sequence
from typing import Any

from openai import OpenAI

from .base import BaseAdapter
from ..config import EndpointConfig, GenerationConfig, OutputConfig
from ..exceptions import LLMConfigError
from ..profiles.base import ModelProfile
from ..response import LLMResponse, ToolCall


class OpenAICompatibleAdapter(BaseAdapter):
    """实现 OpenAI 兼容模型接口的公共部分。"""

    def __init__(self, endpoint: EndpointConfig, client: Any = None) -> None:
        """初始化 Adapter，并校验端点是否使用 OpenAI 兼容协议。"""

        super().__init__(endpoint)
        if endpoint.protocol != "openai_compatible":
            raise LLMConfigError(
                f"OpenAI-compatible adapter cannot use protocol {endpoint.protocol!r}."
            )
        self._client = client

    @property
    def client(self) -> Any:
        """只在发送第一次请求时创建 SDK 客户端。"""

        if self._client is None:
            kwargs: dict[str, Any] = {
                "api_key": self.endpoint.api_key,
                "base_url": self.endpoint.base_url,
                "timeout": self.endpoint.timeout,
            }
            if self.endpoint.headers:
                kwargs["default_headers"] = self.endpoint.headers
            self._client = OpenAI(**kwargs)
        return self._client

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
        """构建包含公共字段和自定义适配参数的 SDK 请求。"""

        request = self._build_common_request(
            model, api_mode, messages, generation, output, profile, tools
        )
        self._merge_adapter_options(request, generation.adapter_options)
        return request

    def _build_common_request(
        self,
        model: str,
        api_mode: str,
        messages: Sequence[Mapping[str, Any]],
        generation: GenerationConfig,
        output: OutputConfig,
        profile: ModelProfile,
        tools: Sequence[Mapping[str, Any]] | None = None,
    ) -> dict[str, Any]:
        """校验输入并构建不含自定义适配参数的公共请求字段。"""

        self.validate(profile, api_mode, messages, generation, output, tools)

        request: dict[str, Any] = {"model": model}
        request["messages" if api_mode == "chat_completions" else "input"] = (
            _convert_media_messages(messages, api_mode)
        )

        if generation.max_output_tokens is not None:
            request[profile.output_token_fields[api_mode]] = generation.max_output_tokens
        for field_name in ("temperature", "top_p", "seed", "stop"):
            value = getattr(generation, field_name)
            if value is not None:
                request[field_name] = value

        self._apply_output_format(request, api_mode, output)
        if tools:
            if api_mode != "chat_completions":
                raise LLMConfigError(
                    "Tool calls currently require chat_completions."
                )
            request["tools"] = [
                {
                    "type": "function",
                    "function": dict(tool),
                }
                for tool in tools
            ]
        return request

    @staticmethod
    def _apply_output_format(
        request: dict[str, Any], api_mode: str, output: OutputConfig
    ) -> None:
        """将统一输出格式映射为对应 API 模式的请求字段。"""

        if output.format == "text":
            return
        if api_mode == "chat_completions":
            response_format: dict[str, Any] = {"type": output.format}
            if output.format == "json_schema":
                response_format["json_schema"] = {
                    "name": "response",
                    "schema": output.schema,
                    "strict": True,
                }
            request["response_format"] = response_format
            return

        response_format = {"type": output.format}
        if output.format == "json_schema":
            response_format.update(
                {"name": "response", "schema": output.schema, "strict": True}
            )
        request["text"] = {"format": response_format}

    @staticmethod
    def _merge_adapter_options(
        request: dict[str, Any], adapter_options: dict[str, Any]
    ) -> None:
        """合并自定义适配参数，同时禁止覆盖核心请求字段。"""

        reserved = {"model", "messages", "input", "tools"}
        overlap = reserved.intersection(adapter_options)
        if overlap:
            raise LLMConfigError(
                f"adapter_options cannot override: {', '.join(sorted(overlap))}."
            )
        for key, value in adapter_options.items():
            if isinstance(request.get(key), dict) and isinstance(value, dict):
                request[key] = {**request[key], **value}
            else:
                request[key] = value

    def invoke(self, api_mode: str, request: dict[str, Any]) -> Any:
        """根据 API 模式调用 Chat Completions 或 Responses 接口。"""

        if api_mode == "chat_completions":
            return self.client.chat.completions.create(**request)
        if api_mode == "responses":
            return self.client.responses.create(**request)
        raise LLMConfigError(f"Unsupported API mode: {api_mode!r}.")

    def parse_response(self, response: Any, api_mode: str) -> LLMResponse:
        """从接口响应中提取文本和 Token 用量。"""

        text = (
            _chat_response_text(response)
            if api_mode == "chat_completions"
            else _responses_api_text(response)
        )
        usage = _value(response, "usage")
        input_tokens = _usage_token(usage, "input_tokens", "prompt_tokens")
        output_tokens = _usage_token(usage, "output_tokens", "completion_tokens")
        tool_calls = (
            _chat_response_tool_calls(response)
            if api_mode == "chat_completions"
            else []
        )
        return LLMResponse(
            text=text,
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            raw_response=response,
            tool_calls=tool_calls,
        )


def _convert_media_messages(
    messages: Sequence[Mapping[str, Any]],
    api_mode: str,
) -> list[dict[str, Any]]:
    """逐条处理消息中的文本、图片和视频，生成当前 API 所需格式。"""

    converted: list[dict[str, Any]] = []
    for message in messages:
        item = dict(message)
        content = item.get("content")
        if isinstance(content, list):
            item["content"] = [
                _convert_media_part(part, api_mode)
                if isinstance(part, Mapping)
                else part
                for part in content
            ]
        converted.append(item)
    return converted


def _convert_media_part(part: Mapping[str, Any], api_mode: str) -> dict[str, Any]:
    """把一个文本、图片或视频内容转换成当前 API 要求的字典。"""

    part_type = str(part.get("type", "")).lower()

    if api_mode == "chat_completions":
        if part_type == "image":
            image_url: dict[str, Any] = {"url": _media_source(part)}
            if part.get("detail") is not None:
                image_url["detail"] = part["detail"]
            return {"type": "image_url", "image_url": image_url}
        if part_type == "video":
            return {
                "type": "video_url",
                "video_url": {"url": _media_source(part)},
            }
        return dict(part)

    if part_type == "text":
        return {"type": "input_text", "text": part.get("text", "")}
    if part_type == "image":
        result: dict[str, Any] = {
            "type": "input_image",
            "image_url": _media_source(part),
        }
        if part.get("detail") is not None:
            result["detail"] = part["detail"]
        return result
    if part_type == "image_url":
        image_url = part.get("image_url")
        if isinstance(image_url, Mapping):
            result = {
                "type": "input_image",
                "image_url": image_url.get("url"),
            }
            if image_url.get("detail") is not None:
                result["detail"] = image_url["detail"]
            return result
    if part_type in {"video", "video_url"}:
        raise LLMConfigError("Responses API video input is not supported.")
    return dict(part)


def _media_source(part: Mapping[str, Any]) -> str:
    """获取图片或视频地址；没有 source 时抛出配置错误。"""

    source = part.get("source")
    if not isinstance(source, str) or not source:
        raise LLMConfigError("Media input requires a non-empty source.")
    return source


def _value(obj: Any, name: str, default: Any = None) -> Any:
    """从映射或对象属性中读取字段值。"""

    if isinstance(obj, Mapping):
        return obj.get(name, default)
    return getattr(obj, name, default)


def _usage_token(usage: Any, primary: str, fallback: str) -> int:
    """读取兼容不同 API 字段名的 Token 计数。"""

    if usage is None:
        return 0
    value = _value(usage, primary)
    if value is None:
        value = _value(usage, fallback, 0)
    return int(value or 0)


def _chat_response_text(response: Any) -> str:
    """从 Chat Completions 响应中提取首个候选文本。"""

    choices = _value(response, "choices", []) or []
    if not choices:
        return ""
    message = _value(choices[0], "message")
    return _content_text(_value(message, "content", ""))


def _chat_response_tool_calls(response: Any) -> list[ToolCall]:
    """从 Chat Completions 响应中提取函数工具调用。"""

    choices = _value(response, "choices", []) or []
    if not choices:
        return []
    message = _value(choices[0], "message")
    result = []
    for item in _value(message, "tool_calls", []) or []:
        if _value(item, "type", "function") != "function":
            raise ValueError("only function tool calls are supported.")
        function = _value(item, "function")
        call_id = _value(item, "id")
        name = _value(function, "name")
        if not isinstance(call_id, str) or not call_id:
            raise ValueError("tool call id cannot be empty.")
        if not isinstance(name, str) or not name:
            raise ValueError("tool call name cannot be empty.")
        result.append(
            ToolCall(
                id=call_id,
                name=name,
                arguments=_tool_arguments(_value(function, "arguments")),
            )
        )
    return result


def _tool_arguments(value: Any) -> dict[str, Any]:
    """把工具参数 JSON 转换成字典。"""

    if isinstance(value, Mapping):
        return dict(value)
    if not isinstance(value, str):
        raise ValueError("tool call arguments must be JSON text or an object.")
    try:
        arguments = json.loads(value)
    except json.JSONDecodeError as exc:
        raise ValueError("tool call arguments are not valid JSON.") from exc
    if not isinstance(arguments, dict):
        raise ValueError("tool call arguments must decode to an object.")
    return arguments


def _responses_api_text(response: Any) -> str:
    """从 Responses API 响应中提取并拼接文本。"""

    output_text = _value(response, "output_text")
    if output_text:
        return str(output_text)

    parts: list[str] = []
    for item in _value(response, "output", []) or []:
        for content in _value(item, "content", []) or []:
            if _value(content, "type") in {"output_text", "text"}:
                text = _value(content, "text", "")
                if text:
                    parts.append(str(text))
    return "\n".join(parts)


def _content_text(content: Any) -> str:
    """将字符串或多段响应内容统一转换为文本。"""

    if content is None:
        return ""
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts = []
        for item in content:
            text = _value(item, "text")
            if text:
                parts.append(str(text))
        return "\n".join(parts)
    return str(content)
