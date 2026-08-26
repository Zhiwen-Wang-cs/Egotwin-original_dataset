"""模型名称到 Profile 的显式注册表。"""

from .base import ModelProfile
from .deepseek import DEEPSEEK_V4_PRO_PROFILE
from .gpt import GPT_55_PROFILE, GPT_56_SOL_PROFILE
from .qwen import QWEN_35_397B_PROFILE, QWEN_VL_MAX_PROFILE


PROFILE_REGISTRY: dict[str, ModelProfile] = {
    "gpt-5.5": GPT_55_PROFILE,
    "gpt-5.6-sol": GPT_56_SOL_PROFILE,
    "Qwen/Qwen3.5-397B-A17B": QWEN_35_397B_PROFILE,
    "qwen-vl-max": QWEN_VL_MAX_PROFILE,
    "deepseek-v4-pro": DEEPSEEK_V4_PRO_PROFILE,
}
