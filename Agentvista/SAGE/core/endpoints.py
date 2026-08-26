"""SAGE 使用的模型网关配置实例。"""

import os
from functools import cache

from .config import EndpointConfig


@cache
def get_vapi_endpoint() -> EndpointConfig:
    """按需创建并复用 VAPI 端点。"""

    return EndpointConfig(
        name="vapi",
        base_url=os.environ["VAPI_API_URL"],
        api_key=os.environ["VAPI_API_KEY"],
        protocol="openai_compatible",
        timeout=120,
    )


@cache
def get_silicon_endpoint() -> EndpointConfig:
    """按需创建并复用 Silicon 端点。"""

    return EndpointConfig(
        name="silicon",
        base_url=os.environ["SILICON_API_URL"],
        api_key=os.environ["SILICON_API_KEY"],
        protocol="openai_compatible",
        timeout=120,
    )


@cache
def get_xyw_endpoint() -> EndpointConfig:
    """按需创建并复用 XYW 端点。"""

    return EndpointConfig(
        name="xyw",
        base_url=os.environ["XYW_API_URL"],
        api_key=os.environ["XYW_API_KEY"],
        protocol="openai_compatible",
        timeout=120,
        headers={"User-Agent": "curl/8.0"},
    )


@cache
def get_xjy_endpoint() -> EndpointConfig:
    """按需创建并复用 XJY 端点。"""

    return EndpointConfig(
        name="XJY",
        base_url=os.environ["XJY_API_URL"],
        api_key=os.environ["XJY_API_KEY"],
        protocol="openai_compatible",
        timeout=210,
        headers={"User-Agent": "curl/8.0"},
    )
