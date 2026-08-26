"""调用 Tavily 搜索接口。"""

from __future__ import annotations

from typing import Any

import requests


_SEARCH_ENDPOINT = "https://api.tavily.com/search"


def search_tavily(
    api_key: str,
    query: str,
    max_results: int,
    timeout: float,
) -> list[dict[str, Any]]:
    """请求 Tavily 并转换为统一搜索结果。"""

    try:
        response = requests.post(
            _SEARCH_ENDPOINT,
            headers={
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json",
            },
            json={
                "query": query,
                "search_depth": "basic",
                "include_answer": False,
                "include_raw_content": False,
                "max_results": max_results,
            },
            timeout=timeout,
        )
        response.raise_for_status()
        payload = response.json()
    except ValueError as exc:
        raise RuntimeError("Tavily web search returned invalid JSON.") from exc
    except requests.RequestException as exc:
        raise RuntimeError("Tavily web search request failed.") from exc

    if not isinstance(payload, dict):
        raise RuntimeError("Tavily web search returned an invalid response.")

    tavily_results = payload.get("results", [])
    if not isinstance(tavily_results, list):
        raise RuntimeError("Tavily search results must be a list.")

    results = []
    for item in tavily_results[:max_results]:
        if not isinstance(item, dict):
            continue
        title = item.get("title")
        url = item.get("url")
        snippet = item.get("content", "")
        if not isinstance(title, str) or not isinstance(url, str):
            continue
        results.append(
            {
                "title": title,
                "url": url,
                "snippet": snippet if isinstance(snippet, str) else "",
            }
        )
    return results
