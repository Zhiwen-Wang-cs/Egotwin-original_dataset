"""演示如何串联 SAGE 联网搜索和网页读取工具。"""

from datetime import datetime
import re
from zoneinfo import ZoneInfo

from SAGE.tools.registry import ToolRegistry
from SAGE.tools.web.search import create_web_search_tool
from SAGE.tools.web.visit import create_web_visit_tool


_DURATION_PATTERN = re.compile(r"^\d{2}:\d{2}$")
_CHANGE_PATTERN = re.compile(r"^\d+%$")
_ACTION_LABELS = {"播放", "添加到歌单", "分享"}


def _extract_top_songs(
    content: str,
    limit: int = 5,
) -> list[dict[str, str]]:
    """把 QQ 音乐榜单正文整理为前几名歌曲。"""

    lines = [line.strip() for line in content.splitlines() if line.strip()]
    if "时长" not in lines:
        return []

    songs = []
    index = lines.index("时长") + 1
    while index < len(lines) and len(songs) < limit:
        if not lines[index].isdigit():
            index += 1
            continue

        rank = lines[index]
        index += 1

        change = ""
        if index < len(lines) and _CHANGE_PATTERN.fullmatch(lines[index]):
            change = lines[index]
            index += 1

        if index < len(lines) and lines[index] == "MV":
            index += 1
        if index >= len(lines):
            break

        song = lines[index]
        index += 1
        while index < len(lines) and lines[index] in _ACTION_LABELS:
            index += 1

        artists = []
        while index < len(lines) and not _DURATION_PATTERN.fullmatch(lines[index]):
            if lines[index] != "/":
                artists.append(lines[index])
            index += 1
        if index >= len(lines):
            break

        duration = lines[index]
        index += 1
        songs.append(
            {
                "rank": rank,
                "song": song,
                "artist": " / ".join(artists),
                "duration": duration,
                "change": change,
            }
        )

    return songs


def main() -> None:
    """搜索并读取当天的 QQ 音乐流行指数榜。"""

    registry = ToolRegistry()
    registry.register(create_web_search_tool())
    registry.register(create_web_visit_tool(max_chars=2000))

    now = datetime.now(ZoneInfo("Asia/Shanghai"))
    today = f"{now.year}年{now.month}月{now.day}日"
    page_date = now.strftime("%Y-%m-%d")
    query = f"QQ音乐 流行指数榜 {today} 官方"

    search_result = registry.execute(
        "web_search",
        {
            "query": query,
            "max_results": 5,
        },
    )

    results = search_result["results"]
    print(f"联网时间：{now.strftime('%Y-%m-%d %H:%M:%S %Z')}")
    print(f"实际查询词：{query}")
    print(f"搜索服务：{search_result['provider']}")

    if not results:
        print("没有找到 QQ 音乐榜单网页。")
        return

    selected_result = results[0]
    for item in results:
        if "y.qq.com" in item["url"] and "toplist/4" in item["url"]:
            selected_result = item
            break

    page = registry.execute(
        "web_visit",
        {"url": selected_result["url"]},
    )
    print(f"官方网页：{page['title']}")
    print(f"官方来源：{page['url']}")
    print(f"榜单包含今天日期：{page_date in page['content']}")

    songs = _extract_top_songs(page["content"])
    if not songs:
        print("未能从网页正文中识别榜单结构。")
        return

    print(f"\nQQ音乐流行指数榜（{page_date}）")
    for song in songs:
        print(f"\n{song['rank']}. {song['song']}")
        print(f"   歌手：{song['artist']}")
        print(f"   时长：{song['duration']}")
        if song["change"]:
            print(f"   指数变化：{song['change']}")


if __name__ == "__main__":
    main()
