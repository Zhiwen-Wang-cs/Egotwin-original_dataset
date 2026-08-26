"""原始 AgentVista 工具实现使用的兼容基类。"""

from abc import ABC, abstractmethod
from typing import Any


class BaseTool(ABC):
    """保留原始工具类需要的最小公共接口。"""

    name = ""
    description = ""
    parameters: dict[str, Any] = {}

    def __init__(self, config: dict[str, Any] | None = None) -> None:
        """保存工具配置并校验工具名称。"""

        self.config = config or {}
        if not self.name:
            raise ValueError("Tool must have a name")

    @abstractmethod
    def call(self, params: str | dict[str, Any], **kwargs: Any) -> Any:
        """执行工具并返回原始工具结果。"""

        raise NotImplementedError
