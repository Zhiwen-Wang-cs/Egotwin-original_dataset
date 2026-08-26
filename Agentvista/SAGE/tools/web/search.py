"""创建可选择搜索服务商的 SAGE 联网搜索工具。"""

from __future__ import annotations

import os
from typing import Annotated, Any

from ..base import Tool
from .config import WEB_SEARCH_PROVIDER, WEB_SEARCH_TIMEOUT
from .providers.serper import search_serper
from .providers.tavily import search_tavily


def create_web_search_tool(
    api_key: str | None = None,
    timeout: float | None = None,
    provider: str | None = None,
) -> Tool:
    """按配置创建返回统一结构的联网搜索工具。"""

    selected_provider = WEB_SEARCH_PROVIDER if provider is None else provider
    if not isinstance(selected_provider, str):
        raise ValueError("web search provider must be serper or tavily.")

    normalized_provider = selected_provider.strip().lower()
    if normalized_provider == "serper":
        search_provider = search_serper
        api_key_env = "SERPER_API_KEY"
    elif normalized_provider == "tavily":
        search_provider = search_tavily
        api_key_env = "TAVILY_API_KEY"
    else:
        raise ValueError("web search provider must be serper or tavily.")

    selected_api_key = os.getenv(api_key_env) if api_key is None else api_key
    if not isinstance(selected_api_key, str) or not selected_api_key.strip():
        raise ValueError(f"{api_key_env} cannot be empty.")

    selected_timeout = WEB_SEARCH_TIMEOUT if timeout is None else timeout
    if (
        isinstance(selected_timeout, bool)
        or not isinstance(selected_timeout, (int, float))
        or selected_timeout <= 0
    ):
        raise ValueError("web search timeout must be positive.")

    normalized_api_key = selected_api_key.strip()
    normalized_timeout = float(selected_timeout)

    def web_search(
        query: Annotated[str, "需要提交给搜索服务的内容。"],
        max_results: Annotated[
            int,
            "最多返回的搜索结果数量，取值范围为1到10。",
        ] = 5,
    ) -> dict[str, Any]:
        """搜索互联网并返回标题、网址和摘要。"""

        if not isinstance(query, str) or not query.strip():
            raise ValueError("web search query cannot be empty.")
        if (
            isinstance(max_results, bool)
            or not isinstance(max_results, int)
            or not 1 <= max_results <= 10
        ):
            raise ValueError("web search max_results must be between 1 and 10.")

        normalized_query = query.strip()
        results = search_provider(
            api_key=normalized_api_key,
            query=normalized_query,
            max_results=max_results,
            timeout=normalized_timeout,
        )
        return {
            "query": normalized_query,
            "provider": normalized_provider,
            "count": len(results),
            "results": results,
        }

    return Tool.from_function(
        name="web_search",
        description="搜索互联网，返回相关网页的标题、网址和摘要。",
        function=web_search,
    )
