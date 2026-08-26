"""维护四个 AgentVista 工具的任务级执行状态。"""

from __future__ import annotations

import json
import os
import re
from dataclasses import dataclass
from pathlib import Path
from types import SimpleNamespace
from typing import Any

from PIL import Image

from run.media_loader import image_data_uri, process_image
from run.state import TaskState
from tools.legacy import load_original_tool_class


@dataclass
class ToolExecution:
    """记录一次真实工具执行及其模型反馈。"""

    tool_name: str
    parameters: dict[str, Any]
    result: Any
    processed_result: Any
    feedback_messages: list[dict[str, Any]]
    new_images: list[tuple[str, Image.Image]]
    error: bool = False


class ToolEnvironment:
    """把原始工具行为绑定到当前任务的图片和内核状态。"""

    def __init__(
        self,
        state: TaskState,
        save_dir: Path,
        tool_configs: dict[str, Any],
        max_pixels: int,
        min_pixels: int,
        web_search_max_calls: int,
        image_search_max_calls: int,
    ) -> None:
        """为当前任务创建独立工具实例、调用计数和图片状态。"""

        self.state = state
        self.save_dir = save_dir
        self.tool_configs = tool_configs
        self.max_pixels = max_pixels
        self.min_pixels = min_pixels
        self.instances: dict[str, Any] = {}
        self.call_counts: dict[str, int] = {}
        self.call_limits = {
            "web_search": web_search_max_calls,
            "image_search": image_search_max_calls,
        }
        self.last_execution: ToolExecution | None = None

    def _instance(self, name: str) -> Any:
        """按需创建并复用当前任务的原始工具实例。"""

        if name not in self.instances:
            config = dict(self.tool_configs.get(name, {}))
            config["save_dir"] = str(self.save_dir)
            config["args"] = SimpleNamespace(
                max_pixels=self.max_pixels,
                min_pixels=self.min_pixels,
            )
            self.instances[name] = load_original_tool_class(name)(config=config)
        return self.instances[name]

    def _resolve_image_reference(self, arguments: dict[str, Any]) -> None:
        """把反向图片搜索引用转换为当前任务中的真实文件。"""

        value = arguments.get("image_url")
        if not isinstance(value, str) or value.startswith(("http://", "https://")):
            return
        key = os.path.splitext(value)[0]
        image = self.state.image_map.get(key)
        if image is not None:
            path = self.save_dir / f"{key}.jpg"
            if not path.exists():
                process_image(image, self.max_pixels, self.min_pixels).save(path, "JPEG")
            arguments["image_url"] = str(path)
            return
        path = self.save_dir / value
        if path.is_file():
            arguments["image_url"] = str(path)
            return
        raise ValueError(
            f"Image reference {value!r} was not found. Available images: "
            + ", ".join(self.state.image_map)
        )

    def _load_result_images(
        self,
        result: Any,
        tool_name: str,
    ) -> tuple[list[tuple[str, Image.Image]], Any]:
        """读取工具生成图片并把结果中的路径替换为图片名称。"""

        if tool_name in {"image_search", "visit"} or not isinstance(result, str):
            return [], result
        processed = result
        images = []
        for alt_text, reference in re.findall(r"!\[([^\]]*)\]\(([^)]+)\)", result):
            path = Path(reference)
            if not path.is_absolute():
                candidates = [self.save_dir / path]
                work_dir = getattr(self.instances.get(tool_name), "work_dir", None)
                if work_dir:
                    candidates.append(Path(work_dir) / path)
                path = next((item for item in candidates if item.is_file()), path)
            if not path.is_file():
                continue
            with Image.open(path) as source:
                image = source.copy()
            raw_key = Path(alt_text).stem
            key = raw_key if re.fullmatch(r"(?:tool_image|observation)_\d+", raw_key) else ""
            if not key:
                count = sum(name.startswith("tool_image_") for name in self.state.image_map)
                key = f"tool_image_{count + 1}"
            self.state.image_map[key] = image
            process_image(image, self.max_pixels, self.min_pixels).save(
                self.save_dir / f"{key}.jpg", "JPEG"
            )
            images.append((key, image))
            processed = processed.replace(
                f"![{alt_text}]({reference})", f"[Image: {key}, file: {path.name}]"
            )
        return images, processed

    def _feedback(
        self,
        name: str,
        result: Any,
        processed: Any,
        images: list[tuple[str, Image.Image]],
    ) -> list[dict[str, Any]]:
        """把工具生成图片整理成追加给模型的多模态消息。"""

        messages: list[dict[str, Any]] = []
        if images:
            content = [
                {
                    "type": "image_url",
                    "image_url": {
                        "url": image_data_uri(image, self.max_pixels, self.min_pixels)
                    },
                }
                for _, image in images
            ]
            content.append({"type": "text", "text": f"Images from tool output: {processed}"})
            messages.append({"role": "user", "content": content})
        return messages

    def execute(self, name: str, arguments: dict[str, Any]) -> Any:
        """执行 SAGE 注册工具，并保存运行入口需要的完整反馈。"""

        arguments = dict(arguments)
        limit = self.call_limits.get(name)
        count = self.call_counts.get(name, 0)
        if limit is not None and count >= limit:
            error = f"Maximum number of {name!r} calls ({limit}) exceeded."
            self.last_execution = ToolExecution(
                name, arguments, error, error, [], [], error=True
            )
            return {"error": error}
        try:
            if name == "image_search":
                self._resolve_image_reference(arguments)
            kwargs: dict[str, Any] = {}
            if name == "code_interpreter":
                kwargs["image_map"] = self.state.image_map.copy()
            if name == "image_search":
                kwargs["save_dir"] = str(self.save_dir)
            result = self._instance(name).call(arguments, **kwargs)
            images, processed = self._load_result_images(result, name)
            self.call_counts[name] = count + 1
            feedback = self._feedback(name, result, processed, images)
            self.last_execution = ToolExecution(
                name, arguments, result, processed, feedback, images
            )
            return processed
        except Exception as exc:
            error = f"Error executing tool {name!r}: {exc}"
            self.last_execution = ToolExecution(
                name, arguments, error, error, [], [], error=True
            )
            return {"error": error}

    def tool_message(self, tool_call_id: str) -> dict[str, Any]:
        """构造与当前工具调用 ID 对应的接口工具消息。"""

        execution = self.last_execution
        if execution is None:
            raise RuntimeError("No tool execution is available.")
        return {
            "role": "tool",
            "tool_call_id": tool_call_id,
            "content": json.dumps(
                {"result": execution.processed_result},
                ensure_ascii=False,
                default=str,
            ),
        }

    def close(self) -> None:
        """释放当前任务创建的 Jupyter 内核等工具资源。"""

        for instance in self.instances.values():
            cleanup = getattr(instance, "__del__", None)
            if callable(cleanup):
                try:
                    cleanup()
                except Exception:
                    pass
