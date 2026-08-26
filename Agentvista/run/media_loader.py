"""读取 AgentVista 图片并构造初始多模态消息。"""

from __future__ import annotations

import base64
import io
import re
from pathlib import Path
from typing import Any

from PIL import Image


def estimate_tokens(text: str) -> int:
    """沿用原始流程的字符数粗略估算 Token。"""

    return len(text) // 4


def process_image(
    image: Image.Image,
    max_pixels: int,
    min_pixels: int,
) -> Image.Image:
    """把图片缩放到指定像素范围并统一转换为 RGB。"""

    image = image.copy()
    pixels = image.width * image.height
    if pixels > max_pixels:
        factor = (max_pixels / pixels) ** 0.5
        image = image.resize(
            (max(1, int(image.width * factor)), max(1, int(image.height * factor))),
            Image.Resampling.LANCZOS,
        )
    pixels = image.width * image.height
    if pixels < min_pixels:
        factor = (min_pixels / pixels) ** 0.5
        image = image.resize(
            (max(28, int(image.width * factor)), max(28, int(image.height * factor))),
            Image.Resampling.LANCZOS,
        )
    return image.convert("RGB")


def image_data_uri(
    image: Image.Image,
    max_pixels: int,
    min_pixels: int,
) -> str:
    """把图片编码成模型接口可直接使用的数据地址。"""

    buffer = io.BytesIO()
    process_image(image, max_pixels, min_pixels).save(buffer, "JPEG", quality=85)
    encoded = base64.b64encode(buffer.getvalue()).decode("ascii")
    return f"data:image/jpeg;base64,{encoded}"


def load_initial_context(
    sample: dict[str, Any],
    image_folder: Path,
    save_dir: Path,
    max_pixels: int,
    min_pixels: int,
) -> tuple[str, dict[str, Image.Image], list[dict[str, Any]], str]:
    """返回清理后的问题、图片映射、接口消息和文本历史。"""

    question = str(sample.get("problem") or sample.get("question") or "")
    image_names = sample.get("images", [])
    if not isinstance(image_names, list):
        raise ValueError("sample images must be a list.")
    placeholder_count = len(re.findall(r"<image>", question, re.IGNORECASE))
    required_count = placeholder_count or len(image_names)
    if required_count and len(image_names) < required_count:
        raise ValueError(
            f"task requires {required_count} images but only {len(image_names)} are listed."
        )

    image_map: dict[str, Image.Image] = {}
    content: list[dict[str, Any]] = []
    history_refs = []
    save_dir.mkdir(parents=True, exist_ok=True)
    for index, relative_name in enumerate(image_names[:required_count]):
        key = "original_image" if index == 0 else f"original_image_{index}"
        path = image_folder / str(relative_name)
        with Image.open(path) as source:
            image = source.copy()
        image_map[key] = image
        processed = process_image(image, max_pixels, min_pixels)
        processed.save(save_dir / f"{key}.jpg", "JPEG")
        content.append(
            {
                "type": "image_url",
                "image_url": {
                    "url": image_data_uri(image, max_pixels, min_pixels),
                },
            }
        )
        history_refs.append(f"[Image: {key}]")

    clean_question = re.sub(r"<image>", "", question, flags=re.IGNORECASE)
    clean_question = re.sub(r"\n+", "\n", clean_question).strip()
    content.append({"type": "text", "text": clean_question})
    history_text = "\n".join(history_refs + [clean_question]).strip()
    return clean_question, image_map, content, history_text
