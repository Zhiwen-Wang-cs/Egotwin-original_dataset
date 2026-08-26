"""创建读取普通 HTML 网页正文的 SAGE 工具。"""

from __future__ import annotations

from typing import Annotated, Any
from urllib.parse import urlparse

import requests
from bs4 import BeautifulSoup

from ..base import Tool
from .config import WEB_VISIT_MAX_CHARS, WEB_VISIT_TIMEOUT


_BROWSER_USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"
)


def create_web_visit_tool(
    timeout: float | None = None,
    max_chars: int | None = None,
) -> Tool:
    """创建提取网页标题和正文的工具。"""

    selected_timeout = WEB_VISIT_TIMEOUT if timeout is None else timeout
    if (
        isinstance(selected_timeout, bool)
        or not isinstance(selected_timeout, (int, float))
        or selected_timeout <= 0
    ):
        raise ValueError("web visit timeout must be positive.")

    selected_max_chars = WEB_VISIT_MAX_CHARS if max_chars is None else max_chars
    if (
        isinstance(selected_max_chars, bool)
        or not isinstance(selected_max_chars, int)
        or selected_max_chars <= 0
    ):
        raise ValueError("web visit max_chars must be a positive integer.")

    normalized_timeout = float(selected_timeout)

    def web_visit(
        url: Annotated[str, "需要读取正文的HTTP或HTTPS网页地址。"],
    ) -> dict[str, Any]:
        """下载 HTML 并返回清理后的网页正文。"""

        if not isinstance(url, str) or not url.strip():
            raise ValueError("web visit URL cannot be empty.")

        normalized_url = url.strip()
        parsed_url = urlparse(normalized_url)
        if parsed_url.scheme not in {"http", "https"} or not parsed_url.netloc:
            raise ValueError("web visit URL must use HTTP or HTTPS.")

        try:
            response = requests.get(
                normalized_url,
                headers={"User-Agent": _BROWSER_USER_AGENT},
                timeout=normalized_timeout,
            )
            response.raise_for_status()
        except requests.RequestException as exc:
            raise RuntimeError("web visit request failed.") from exc

        content_type = response.headers.get("Content-Type", "")
        media_type = content_type.split(";", 1)[0].strip().lower()
        if media_type and media_type not in {
            "text/html",
            "application/xhtml+xml",
        }:
            raise RuntimeError("web visit only supports HTML pages.")

        soup = BeautifulSoup(response.text, "html.parser")
        for element in soup(["script", "style", "noscript"]):
            element.decompose()

        title = soup.title.get_text(" ", strip=True) if soup.title else ""
        content_root = soup.find("article") or soup.find("main") or soup.body or soup
        lines = [
            line.strip()
            for line in content_root.get_text("\n").splitlines()
            if line.strip()
        ]
        content = "\n".join(lines)
        truncated = len(content) > selected_max_chars

        return {
            "url": response.url,
            "title": title,
            "content": content[:selected_max_chars],
            "truncated": truncated,
        }

    return Tool.from_function(
        name="web_visit",
        description="读取普通HTML网页，返回网页标题和清理后的正文。",
        function=web_visit,
    )
