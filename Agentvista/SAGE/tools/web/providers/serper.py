"""调用 Serper.dev 的 Google 搜索接口。"""

from __future__ import annotations

from typing import Any

import requests


_SEARCH_ENDPOINT = "https://google.serper.dev/search"


def search_serper(
    api_key: str,
    query: str,
    max_results: int,
    timeout: float,
) -> list[dict[str, Any]]:
    """请求 Serper 并转换为统一搜索结果。"""

    try:
        response = requests.post(
            _SEARCH_ENDPOINT,
            headers={
                "X-API-KEY": api_key,
                "Content-Type": "application/json",
            },
            json={"q": query, "num": max_results},
            timeout=timeout,
        )
        response.raise_for_status()
        payload = response.json()
    except ValueError as exc:
        raise RuntimeError("Serper web search returned invalid JSON.") from exc
    except requests.RequestException as exc:
        raise RuntimeError("Serper web search request failed.") from exc

    if not isinstance(payload, dict):
        raise RuntimeError("Serper web search returned an invalid response.")

    organic_results = payload.get("organic", [])
    if not isinstance(organic_results, list):
        raise RuntimeError("Serper organic search results must be a list.")

    results = []
    for item in organic_results[:max_results]:
        if not isinstance(item, dict):
            continue
        title = item.get("title")
        url = item.get("link")
        snippet = item.get("snippet", "")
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
