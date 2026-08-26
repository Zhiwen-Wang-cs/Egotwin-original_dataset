"""定义上下文构建使用的信息包和配置。"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import datetime
from math import ceil
from typing import Any


def estimate_tokens(text: str) -> int:
    """估算文本占用的Token数量。

    Args:
        text: 需要估算Token数量的文本。

    Returns:
        文本的大致Token数量。
    """

    chinese_count = sum("\u4e00" <= char <= "\u9fff" for char in text)
    word_count = len(re.findall(r"[A-Za-z0-9_]+", text))
    return max(1, chinese_count + ceil(word_count * 1.3))


@dataclass
class ContextPacket:
    """保存一条可能进入最终上下文的候选信息。"""

    content: str  # 信息内容
    timestamp: datetime  # 信息产生时间
    token_count: int  # 信息占用的Token数量
    relevance_score: float = 0.5  # 与当前问题的相关程度
    metadata: dict[str, Any] = field(default_factory=dict)  # 来源等附加属性

    def __post_init__(self) -> None:
        """校验候选信息的基础字段。"""

        if not isinstance(self.content, str) or not self.content.strip():
            raise ValueError("context packet content cannot be empty.")
        if not isinstance(self.timestamp, datetime):
            raise TypeError("context packet timestamp must be a datetime.")
        if (
            isinstance(self.token_count, bool)
            or not isinstance(self.token_count, int)
            or self.token_count < 1
        ):
            raise ValueError("context packet token_count must be positive.")
        if (
            isinstance(self.relevance_score, bool)
            or not isinstance(self.relevance_score, (int, float))
            or not 0 <= self.relevance_score <= 1
        ):
            raise ValueError(
                "context packet relevance_score must be between 0 and 1."
            )
        if not isinstance(self.metadata, dict):
            raise TypeError("context packet metadata must be a dictionary.")

        self.relevance_score = float(self.relevance_score)


@dataclass
class ContextConfig:
    """保存上下文预算、筛选和压缩配置。"""

    max_tokens: int = 3000  # 最终上下文允许的最大Token数量
    reserve_ratio: float = 0.2  # 为任务描述、分区标签和估算误差预留的比例
    min_relevance: float = 0.1  # 信息进入上下文的最低相关性
    enable_compression: bool = True  # 超出预算时是否压缩上下文
    recency_weight: float = 0.3  # 新近性在最终评分中的权重
    relevance_weight: float = 0.7  # 相关性在最终评分中的权重

    def __post_init__(self) -> None:
        """校验上下文配置。"""

        if (
            isinstance(self.max_tokens, bool)
            or not isinstance(self.max_tokens, int)
            or self.max_tokens < 1
        ):
            raise ValueError("context max_tokens must be positive.")
        if (
            isinstance(self.reserve_ratio, bool)
            or not isinstance(self.reserve_ratio, (int, float))
            or not 0 <= self.reserve_ratio < 1
        ):
            raise ValueError("context reserve_ratio must be between 0 and 1.")
        if (
            isinstance(self.min_relevance, bool)
            or not isinstance(self.min_relevance, (int, float))
            or not 0 <= self.min_relevance <= 1
        ):
            raise ValueError(
                "context min_relevance must be between 0 and 1."
            )
        if not isinstance(self.enable_compression, bool):
            raise TypeError("context enable_compression must be a boolean.")

        weights = (self.recency_weight, self.relevance_weight)
        if any(
            isinstance(weight, bool)
            or not isinstance(weight, (int, float))
            or not 0 <= weight <= 1
            for weight in weights
        ):
            raise ValueError("context weights must be between 0 and 1.")
        if abs(sum(weights) - 1) > 1e-6:
            raise ValueError("context weights must add up to 1.")

        self.reserve_ratio = float(self.reserve_ratio)
        self.min_relevance = float(self.min_relevance)
        self.recency_weight = float(self.recency_weight)
        self.relevance_weight = float(self.relevance_weight)
