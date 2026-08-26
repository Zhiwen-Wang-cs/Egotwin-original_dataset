"""显式 Adapter 注册表，不根据模型名称自动检测。"""

from .base import BaseAdapter
from .deepseek import DeepSeekAdapter
from .gpt import GPTAdapter
from .qwen import QwenAdapter
from ..config import EndpointConfig
from ..exceptions import LLMConfigError


ADAPTER_REGISTRY: dict[str, type[BaseAdapter]] = {
    "gpt": GPTAdapter,
    "qwen": QwenAdapter,
    "deepseek": DeepSeekAdapter,
}


def create_adapter(name: str, endpoint: EndpointConfig) -> BaseAdapter:
    """创建模型 Profile 明确指定的 Adapter。"""

    adapter_class = ADAPTER_REGISTRY.get(name)
    if adapter_class is None:
        raise LLMConfigError(f"Unknown adapter: {name!r}.")
    return adapter_class(endpoint)
