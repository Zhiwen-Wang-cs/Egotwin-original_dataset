"""定义框架中统一的工具对象。"""

from __future__ import annotations

from collections.abc import Callable
from copy import deepcopy
from inspect import Parameter, isawaitable, signature
from types import UnionType
from typing import (
    Annotated,
    Any,
    Literal,
    Union,
    get_args,
    get_origin,
    get_type_hints,
)


def _annotation_to_schema(annotation: Any) -> dict[str, Any]:
    """把当前工具需要的Python类型转换成JSON Schema。"""

    origin = get_origin(annotation)

    if origin is Annotated:
        base_type, *metadata = get_args(annotation)
        schema = _annotation_to_schema(base_type)
        description = next(
            (item for item in metadata if isinstance(item, str)),
            None,
        )
        if description:
            schema["description"] = description
        return schema

    if origin in (Union, UnionType):
        value_types = [
            item
            for item in get_args(annotation)
            if item is not type(None)
        ]
        if len(value_types) == 1:
            return _annotation_to_schema(value_types[0])
        raise TypeError(f"unsupported tool parameter type: {annotation!r}.")

    if origin is Literal:
        values = get_args(annotation)
        value_types = {type(value) for value in values}
        if len(value_types) != 1:
            raise TypeError("literal tool parameters must use one value type.")
        schema = _annotation_to_schema(value_types.pop())
        schema["enum"] = list(values)
        return schema

    if origin is list:
        item_types = get_args(annotation)
        if len(item_types) != 1:
            raise TypeError("list tool parameters must define one item type.")
        return {
            "type": "array",
            "items": _annotation_to_schema(item_types[0]),
        }

    if origin is dict or annotation is dict:
        return {"type": "object"}

    primitive_types = {
        str: "string",
        int: "integer",
        float: "number",
        bool: "boolean",
    }
    json_type = primitive_types.get(annotation)
    if json_type is None:
        raise TypeError(f"unsupported tool parameter type: {annotation!r}.")

    return {"type": json_type}


class Tool:
    """保存工具定义，并执行绑定的 Python 函数。"""

    def __init__(
        self,
        name: str,
        description: str,
        parameters: dict[str, Any],
        function: Callable[..., Any],
    ) -> None:
        """创建工具并检查基础定义。"""

        name = name.strip()
        description = description.strip()

        if not name:
            raise ValueError("tool name cannot be empty.")
        if not description:
            raise ValueError("tool description cannot be empty.")
        if not isinstance(parameters, dict):
            raise TypeError("tool parameters must be a dictionary.")
        if parameters.get("type") != "object":
            raise ValueError("tool parameters must be an object JSON Schema.")
        if not callable(function):
            raise TypeError("tool function must be callable.")

        properties = parameters.get("properties", {})
        required = parameters.get("required", [])

        if not isinstance(properties, dict):
            raise TypeError("tool parameter properties must be a dictionary.")
        if not isinstance(required, list) or not all(
            isinstance(name, str)
            for name in required
        ):
            raise TypeError("tool required parameters must be a list of names.")

        unknown_required = [
            name
            for name in required
            if name not in properties
        ]
        if unknown_required:
            raise ValueError(
                "required parameters are missing from properties: "
                + ", ".join(unknown_required)
            )

        self.name = name
        self.description = description
        self.parameters = deepcopy(parameters)
        self.function = function

    @classmethod
    def from_function(
        cls,
        name: str,
        description: str,
        function: Callable[..., Any],
    ) -> Tool:
        """根据函数签名创建工具及其参数定义。"""

        function_signature = signature(function)
        type_hints = get_type_hints(function, include_extras=True)
        properties: dict[str, Any] = {}
        required: list[str] = []

        for parameter in function_signature.parameters.values():
            if parameter.kind not in (
                Parameter.POSITIONAL_OR_KEYWORD,
                Parameter.KEYWORD_ONLY,
            ):
                raise TypeError(
                    "tool functions cannot use positional-only, *args, or **kwargs."
                )

            annotation = type_hints.get(parameter.name)
            if annotation is None:
                raise TypeError(
                    f"tool parameter {parameter.name!r} must have a type annotation."
                )

            properties[parameter.name] = _annotation_to_schema(annotation)
            if parameter.default is Parameter.empty:
                required.append(parameter.name)

        return cls(
            name=name,
            description=description,
            parameters={
                "type": "object",
                "properties": properties,
                "required": required,
                "additionalProperties": False,
            },
            function=function,
        )

    def run(self, arguments: dict[str, Any]) -> Any:
        """把参数交给绑定的 Python 函数执行。"""

        if not isinstance(arguments, dict):
            raise TypeError("tool arguments must be a dictionary.")

        return self.function(**arguments)

    async def run_async(self, arguments: dict[str, Any]) -> Any:
        """执行工具，并等待可能产生的异步结果。"""

        result = self.run(arguments)
        if isawaitable(result):
            return await result

        return result

    def to_dict(self) -> dict[str, Any]:
        """返回当前一个工具的完整定义。"""

        return {
            "name": self.name,
            "description": self.description,
            "parameters": deepcopy(self.parameters),
        }

    def __str__(self) -> str:
        """返回便于阅读的工具名称。"""

        return f"Tool(name={self.name})"
