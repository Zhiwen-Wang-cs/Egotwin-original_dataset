"""把本地或在线图片、视频整理成统一输入。"""

from __future__ import annotations

import base64
import mimetypes
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal


MediaSourceType = Literal["file", "url"]
ImageDetail = Literal["auto", "low", "high"]


@dataclass(frozen=True)
class ImageInput:
    """保存一张可以发送给模型的图片。"""

    source: str
    source_type: MediaSourceType
    detail: ImageDetail | None = None

    def to_dict(self) -> dict[str, Any]:
        """转换成 Message 交给 Adapter 的图片字典。"""

        result: dict[str, Any] = {
            "type": "image",
            "source": self.source,
        }
        if self.detail is not None:
            result["detail"] = self.detail
        return result


@dataclass(frozen=True)
class VideoInput:
    """保存一个可以发送给模型的视频。"""

    source: str
    source_type: MediaSourceType

    def to_dict(self) -> dict[str, str]:
        """转换成 Message 交给 Adapter 的视频字典。"""

        return {
            "type": "video",
            "source": self.source,
        }


MediaInput = ImageInput | VideoInput


def image_input(
    source: str,
    source_type: MediaSourceType,
    detail: ImageDetail | None = None,
) -> ImageInput:
    """创建图片输入；file 读取本地文件，url 保留在线地址。"""

    if detail not in {None, "auto", "low", "high"}:
        raise ValueError("image detail must be auto, low, high, or None.")
    return ImageInput(
        source=_normalize_source(source, source_type, "image"),
        source_type=source_type,
        detail=detail,
    )


def video_input(source: str, source_type: MediaSourceType) -> VideoInput:
    """创建视频输入；file 读取本地文件，url 保留在线地址。"""

    return VideoInput(
        source=_normalize_source(source, source_type, "video"),
        source_type=source_type,
    )


def _normalize_source(
    source: str,
    source_type: MediaSourceType,
    media_type: Literal["image", "video"],
) -> str:
    """本地文件转成 Base64 Data URL；在线地址检查后直接返回。"""

    if source_type == "url":
        url = source.strip()
        if not url.startswith(("http://", "https://")):
            raise ValueError("media URL must start with http:// or https://.")
        return url

    if source_type != "file":
        raise ValueError("source_type must be file or url.")

    path = Path(source)
    if not path.is_file():
        raise FileNotFoundError(f"Media file does not exist: {path}")

    mime_type, _ = mimetypes.guess_type(path.name)
    if mime_type is None or not mime_type.startswith(f"{media_type}/"):
        raise ValueError(f"File is not a recognized {media_type}: {path}")

    payload = base64.b64encode(path.read_bytes()).decode("ascii")
    return f"data:{mime_type};base64,{payload}"
