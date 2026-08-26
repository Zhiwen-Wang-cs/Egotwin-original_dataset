"""把本地文本、文档和媒体文件转换成 RAG Document。"""

from __future__ import annotations

import math
import mimetypes
import subprocess
import tempfile
from pathlib import Path
from typing import Any
from uuid import NAMESPACE_URL, uuid5

from SAGE.core.llm import LLM
from SAGE.core.message import Message
from SAGE.rag.document import Document


_TEXT_SUFFIXES = {".md", ".markdown", ".txt"}
_OFFICE_SUFFIXES = {".doc", ".docx", ".pdf", ".ppt", ".pptx", ".xls", ".xlsx"}
_IMAGE_SUFFIXES = {".gif", ".jpeg", ".jpg", ".png", ".webp"}
_AUDIO_SUFFIXES = {".aac", ".flac", ".m4a", ".mp3", ".ogg", ".wav"}
_VIDEO_SUFFIXES = {".avi", ".mkv", ".mov", ".mp4", ".webm"}


class DocumentLoader:
    """根据文件类型把本地文件转换成 Markdown 文档。"""

    def __init__(
        self,
        vision_llm: LLM | None = None,
        whisper_model: str = "base",
        video_frame_interval: float = 5,
        max_video_frames: int = 20,
    ) -> None:
        if not isinstance(whisper_model, str) or not whisper_model.strip():
            raise ValueError("whisper_model cannot be empty.")
        if (
            isinstance(video_frame_interval, bool)
            or not isinstance(video_frame_interval, (int, float))
            or video_frame_interval <= 0
        ):
            raise ValueError("video_frame_interval must be positive.")
        if (
            isinstance(max_video_frames, bool)
            or not isinstance(max_video_frames, int)
            or max_video_frames < 1
        ):
            raise ValueError("max_video_frames must be a positive integer.")

        self.vision_llm = vision_llm
        self.whisper_model = whisper_model.strip()
        self.video_frame_interval = float(video_frame_interval)
        self.max_video_frames = max_video_frames
        self._whisper: Any = None

    def load(self, file_path: str) -> Document:
        """识别本地文件类型并转换成统一文档。"""

        path = Path(file_path).expanduser().resolve()
        if not path.is_file():
            raise FileNotFoundError(f"Document file does not exist: {path}")

        suffix = path.suffix.lower()
        metadata: dict[str, Any] = {
            "modality": self._modality(suffix),
            "mime_type": mimetypes.guess_type(path.name)[0],
        }
        if suffix in _TEXT_SUFFIXES:
            content = self._load_text(path)
        elif suffix in _OFFICE_SUFFIXES:
            content = self._load_office(path)
        elif suffix in _IMAGE_SUFFIXES:
            content = self._load_image(path)
        elif suffix in _AUDIO_SUFFIXES:
            content = self._load_audio(path)
        elif suffix in _VIDEO_SUFFIXES:
            content, video_metadata = self._load_video(path)
            metadata.update(video_metadata)
        else:
            raise ValueError(f"Unsupported document file type: {suffix or path.name}")

        document_id = uuid5(
            NAMESPACE_URL,
            f"sage-rag-document:{path}",
        ).hex
        return Document(
            id=document_id,
            content=content,
            source=str(path),
            metadata=metadata,
        )

    @staticmethod
    def _load_text(path: Path) -> str:
        """读取 UTF-8 文本和 Markdown 文件。"""

        return path.read_text(encoding="utf-8")

    @staticmethod
    def _load_office(path: Path) -> str:
        """使用 MarkItDown 把 PDF 和 Office 文件转换成 Markdown。"""

        try:
            from markitdown import MarkItDown
        except ImportError as exc:
            raise RuntimeError(
                "MarkItDown is required to load PDF and Office files."
            ) from exc

        result = MarkItDown().convert(str(path))
        content = getattr(result, "text_content", None)
        if not isinstance(content, str) or not content.strip():
            raise RuntimeError(f"MarkItDown returned no text for: {path}")
        return content

    def _load_image(self, path: Path) -> str:
        """调用多模态模型提取图片中的文字和视觉信息。"""

        description = self._describe_images(
            [path],
            "请提取图片中的文字并描述重要视觉内容，使用简洁的 Markdown。",
        )
        return f"# {path.name}\n\n{description}"

    def _load_audio(self, path: Path) -> str:
        """使用 Whisper 把音频转写成文本。"""

        transcript = self._transcribe_audio(path)
        if not transcript:
            raise RuntimeError(f"Whisper returned no transcript for: {path}")
        return f"# {path.name}\n\n## 音频转写\n\n{transcript}"

    def _load_video(self, path: Path) -> tuple[str, dict[str, Any]]:
        """组合视频抽帧描述和音频转写结果。"""

        with tempfile.TemporaryDirectory(prefix="sage-rag-video-") as temp_dir:
            frame_paths, timestamps, duration = self._sample_video_frames(
                path,
                Path(temp_dir),
            )
            timestamp_text = "、".join(
                f"第{index}张={self._format_timestamp(seconds)}"
                for index, seconds in enumerate(timestamps, 1)
            )
            description = self._describe_images(
                frame_paths,
                "以下图片按时间顺序来自同一个视频，时间对应关系为："
                f"{timestamp_text}。请使用对应时间作为 Markdown 小标题，"
                "描述每张图片中的关键动作、物体和可见文字。",
            )

            audio_path = Path(temp_dir) / "audio.wav"
            transcript = ""
            if self._extract_audio(path, audio_path):
                transcript = self._transcribe_audio(audio_path)

        sections = [f"# {path.name}", "## 画面描述", description]
        if transcript:
            sections.extend(["## 音频转写", transcript])
        return "\n\n".join(sections), {
            "duration_seconds": duration,
            "frame_timestamps": timestamps,
        }

    def _describe_images(self, paths: list[Path], prompt: str) -> str:
        """把一张图片或一组视频帧交给多模态模型描述。"""

        if self.vision_llm is None:
            raise RuntimeError("vision_llm is required to load images and videos.")
        if not self.vision_llm.profile.supports_image:
            raise ValueError(
                f"Model {self.vision_llm.model!r} does not support image input."
            )

        message = Message(role="user", content=prompt)
        for path in paths:
            message.add_image(str(path), source_type="file")
        response = self.vision_llm.complete([message.to_dict()])
        if not response.text.strip():
            raise RuntimeError("Vision model returned no description.")
        return response.text.strip()

    def _transcribe_audio(self, path: Path) -> str:
        """延迟加载 Whisper，并返回音频转写文本。"""

        if self._whisper is None:
            try:
                import whisper
            except ImportError as exc:
                raise RuntimeError(
                    "Whisper is required to load audio and video files."
                ) from exc
            self._whisper = whisper.load_model(self.whisper_model)

        result = self._whisper.transcribe(str(path))
        text = result.get("text") if isinstance(result, dict) else None
        return text.strip() if isinstance(text, str) else ""

    def _sample_video_frames(
        self,
        path: Path,
        output_dir: Path,
    ) -> tuple[list[Path], list[float], float]:
        """按时间间隔抽取覆盖整个视频且数量不超限的帧。"""

        try:
            import cv2
        except ImportError as exc:
            raise RuntimeError("OpenCV is required to load video files.") from exc

        capture = cv2.VideoCapture(str(path))
        if not capture.isOpened():
            raise RuntimeError(f"Cannot open video file: {path}")
        try:
            fps = float(capture.get(cv2.CAP_PROP_FPS))
            frame_count = int(capture.get(cv2.CAP_PROP_FRAME_COUNT))
            if fps <= 0 or frame_count < 1:
                raise RuntimeError(f"Cannot read video metadata: {path}")

            duration = frame_count / fps
            requested_count = max(1, math.ceil(duration / self.video_frame_interval))
            sample_count = min(requested_count, self.max_video_frames)
            if sample_count == 1:
                timestamps = [0.0]
            else:
                last_time = max(0.0, duration - (1 / fps))
                timestamps = [
                    last_time * index / (sample_count - 1)
                    for index in range(sample_count)
                ]

            frame_paths: list[Path] = []
            valid_timestamps: list[float] = []
            for index, timestamp in enumerate(timestamps, 1):
                capture.set(cv2.CAP_PROP_POS_MSEC, timestamp * 1000)
                success, frame = capture.read()
                if not success:
                    continue
                frame_path = output_dir / f"frame_{index:04d}.jpg"
                if not cv2.imwrite(str(frame_path), frame):
                    continue
                frame_paths.append(frame_path)
                valid_timestamps.append(round(timestamp, 3))
        finally:
            capture.release()

        if not frame_paths:
            raise RuntimeError(f"No frames could be extracted from: {path}")
        return frame_paths, valid_timestamps, round(duration, 3)

    @staticmethod
    def _extract_audio(video_path: Path, audio_path: Path) -> bool:
        """使用 FFmpeg 提取音轨；无音轨时返回 False。"""

        result = subprocess.run(
            [
                "ffmpeg",
                "-loglevel",
                "error",
                "-y",
                "-i",
                str(video_path),
                "-vn",
                "-ac",
                "1",
                "-ar",
                "16000",
                str(audio_path),
            ],
            capture_output=True,
            check=False,
        )
        return result.returncode == 0 and audio_path.is_file()

    @staticmethod
    def _format_timestamp(seconds: float) -> str:
        """把视频秒数转换成便于阅读的分秒格式。"""

        total_seconds = int(round(seconds))
        minutes, remaining_seconds = divmod(total_seconds, 60)
        return f"{minutes:02d}:{remaining_seconds:02d}"

    @staticmethod
    def _modality(suffix: str) -> str:
        """根据文件后缀返回统一模态名称。"""

        if suffix in _TEXT_SUFFIXES or suffix in _OFFICE_SUFFIXES:
            return "text"
        if suffix in _IMAGE_SUFFIXES:
            return "image"
        if suffix in _AUDIO_SUFFIXES:
            return "audio"
        if suffix in _VIDEO_SUFFIXES:
            return "video"
        return "unknown"
