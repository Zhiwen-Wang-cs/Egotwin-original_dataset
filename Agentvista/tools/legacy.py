"""把维护中的原始工具实现加载到当前工具包。"""

from __future__ import annotations

import importlib.util
import sys
from functools import cache
from pathlib import Path
from types import ModuleType

from .tool_registry import get_tool


PROJECT_ROOT = Path(__file__).resolve().parents[1]
ORIGINAL_TOOL_ROOT = Path(__file__).resolve().parent / "legacy_impl"
TOOL_MODULES = {
    "web_search": "web_search.py",
    "image_search": "image_search.py",
    "visit": "visit.py",
    "code_interpreter": "code_interpreter.py",
}


def _load_module(tool_name: str) -> ModuleType:
    """从原始项目路径加载一个工具模块。"""

    path = ORIGINAL_TOOL_ROOT / TOOL_MODULES[tool_name]
    if not path.is_file():
        raise FileNotFoundError(f"Bundled AgentVista tool is missing: {path}")
    module_name = f"tools._agentvista_original_{tool_name}"
    existing = sys.modules.get(module_name)
    if existing is not None:
        return existing
    spec = importlib.util.spec_from_file_location(module_name, path)
    if spec is None or spec.loader is None:
        raise ImportError(f"Cannot load AgentVista tool module: {path}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


@cache
def load_original_tool_class(tool_name: str):
    """按需加载并返回指定原始工具类。"""

    if tool_name not in TOOL_MODULES:
        raise KeyError(f"Unknown AgentVista tool: {tool_name}")
    _load_module(tool_name)
    return get_tool(tool_name)
