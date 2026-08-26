"""按照 Markdown 结构把完整文档切成可检索分块。"""

from __future__ import annotations

import re
from dataclasses import dataclass

from SAGE.rag.document import Document, DocumentChunk


_HEADING_PATTERN = re.compile(r"^(#{1,6})[ \t]+(.+?)[ \t]*$")
_SENTENCE_ENDINGS = "。！？!?"
_CLOSING_MARKS = "”’」』）》】)]}"


@dataclass
class _TextBlock:
    """记录一个内部文本块及其在原文中的位置。"""

    content: str
    start: int
    end: int
    heading_path: str | None
    section_index: int


def chunk_document(
    document: Document,
    chunk_tokens: int = 500,
    overlap_tokens: int = 50,
) -> list[DocumentChunk]:
    """按照标题、段落和近似 Token 数量切分 Markdown 文档。"""

    if not isinstance(document, Document):
        raise TypeError("document must be a Document instance.")
    if (
        isinstance(chunk_tokens, bool)
        or not isinstance(chunk_tokens, int)
        or chunk_tokens < 1
    ):
        raise ValueError("chunk_tokens must be a positive integer.")
    if (
        isinstance(overlap_tokens, bool)
        or not isinstance(overlap_tokens, int)
        or overlap_tokens < 0
        or overlap_tokens >= chunk_tokens
    ):
        raise ValueError(
            "overlap_tokens must be non-negative and smaller than chunk_tokens."
        )

    blocks = []
    for block in _parse_markdown_blocks(document.content):
        blocks.extend(_split_oversized_block(block, chunk_tokens))

    chunk_blocks: list[list[_TextBlock]] = []
    current: list[_TextBlock] = []
    current_tokens = 0
    for block in blocks:
        block_tokens = _approx_token_len(block.content)
        section_changed = (
            current and block.section_index != current[0].section_index
        )
        if section_changed:
            chunk_blocks.append(current)
            current = []
            current_tokens = 0

        if not current:
            current = [block]
            current_tokens = block_tokens
            continue
        if current_tokens + block_tokens <= chunk_tokens:
            current.append(block)
            current_tokens += block_tokens
            continue

        chunk_blocks.append(current)
        # 当前分块已满，复制尾部完整文本块到下一分块以保留边界上下文。
        overlap = _tail_overlap(current, overlap_tokens)
        overlap_size = sum(
            _approx_token_len(item.content)
            for item in overlap
        )
        if overlap and overlap_size + block_tokens <= chunk_tokens:
            current = [*overlap, block]
            current_tokens = overlap_size + block_tokens
        else:
            current = [block]
            current_tokens = block_tokens

    if current:
        chunk_blocks.append(current)

    metadata = dict(document.metadata)
    if document.source is not None:
        metadata["source"] = document.source

    chunks: list[DocumentChunk] = []
    for chunk_index, grouped_blocks in enumerate(chunk_blocks):
        start = grouped_blocks[0].start
        end = grouped_blocks[-1].end
        chunks.append(
            DocumentChunk(
                document_id=document.id,
                content=document.content[start:end],
                chunk_index=chunk_index,
                start=start,
                end=end,
                heading_path=grouped_blocks[-1].heading_path,
                metadata=metadata,
            )
        )
    return chunks


def _parse_markdown_blocks(text: str) -> list[_TextBlock]:
    """根据标题和空行提取带原文位置的自然段。"""

    blocks: list[_TextBlock] = []
    heading_stack: list[tuple[int, str]] = []
    section_index = 0
    paragraph_start: int | None = None
    paragraph_end = 0
    paragraph_heading: str | None = None
    paragraph_section = 0

    def flush_paragraph() -> None:
        nonlocal paragraph_start
        if paragraph_start is None:
            return
        start, end = _trim_range(text, paragraph_start, paragraph_end)
        if start < end:
            blocks.append(
                _TextBlock(
                    content=text[start:end],
                    start=start,
                    end=end,
                    heading_path=paragraph_heading,
                    section_index=paragraph_section,
                )
            )
        paragraph_start = None

    offset = 0
    for raw_line in text.splitlines(keepends=True):
        line_start = offset
        offset += len(raw_line)
        line = raw_line.rstrip("\r\n")
        stripped = line.strip()
        heading_match = _HEADING_PATTERN.match(stripped)
        if heading_match:
            flush_paragraph()
            level = len(heading_match.group(1))
            title = heading_match.group(2).strip()
            heading_stack = [
                item
                for item in heading_stack
                if item[0] < level
            ]
            heading_stack.append((level, title))
            section_index += 1
            continue
        if not stripped:
            flush_paragraph()
            continue

        if paragraph_start is None:
            paragraph_start = line_start
            paragraph_heading = (
                " > ".join(title for _, title in heading_stack)
                if heading_stack
                else None
            )
            paragraph_section = section_index
        paragraph_end = line_start + len(line)

    flush_paragraph()
    if blocks:
        return blocks

    start, end = _trim_range(text, 0, len(text))
    heading_path = (
        " > ".join(title for _, title in heading_stack)
        if heading_stack
        else None
    )
    return [
        _TextBlock(
            content=text[start:end],
            start=start,
            end=end,
            heading_path=heading_path,
            section_index=section_index,
        )
    ]


def _split_oversized_block(
    block: _TextBlock,
    chunk_tokens: int,
) -> list[_TextBlock]:
    """优先按句子拆分超长段落，必要时再按长度拆分。"""

    if _approx_token_len(block.content) <= chunk_tokens:
        return [block]

    result: list[_TextBlock] = []
    for local_start, local_end in _sentence_ranges(block.content):
        sentence = _sub_block(block, local_start, local_end)
        if sentence is None:
            continue
        if _approx_token_len(sentence.content) <= chunk_tokens:
            result.append(sentence)
        else:
            result.extend(_hard_split_block(sentence, chunk_tokens))
    return result


def _sentence_ranges(text: str) -> list[tuple[int, int]]:
    """返回包含结束标点的句子位置范围。"""

    ranges: list[tuple[int, int]] = []
    start = 0
    index = 0
    while index < len(text):
        character = text[index]
        is_ending = character in _SENTENCE_ENDINGS
        if character == ".":
            next_index = index + 1
            is_ending = (
                next_index == len(text)
                or text[next_index].isspace()
                or text[next_index] in _CLOSING_MARKS
            )
        if not is_ending:
            index += 1
            continue

        end = index + 1
        while end < len(text) and (
            text[end] in _SENTENCE_ENDINGS
            or text[end] == "."
            or text[end] in _CLOSING_MARKS
        ):
            end += 1
        ranges.append((start, end))
        start = end
        index = end

    if start < len(text):
        ranges.append((start, len(text)))
    return ranges


def _hard_split_block(
    block: _TextBlock,
    chunk_tokens: int,
) -> list[_TextBlock]:
    """反复二分定位合规终点，将超长句子切成多个不超限文本块。"""

    result: list[_TextBlock] = []
    local_start = 0
    while local_start < len(block.content):
        while (
            local_start < len(block.content)
            and block.content[local_start].isspace()
        ):
            local_start += 1
        if local_start >= len(block.content):
            break

        # 二分查找从当前起点出发且不超限的最远终点。
        low = local_start + 1
        high = len(block.content)
        best_end = low
        while low <= high:
            middle = (low + high) // 2
            size = _approx_token_len(block.content[local_start:middle])
            if size <= chunk_tokens:
                best_end = middle
                low = middle + 1
            else:
                high = middle - 1

        part = _sub_block(block, local_start, best_end)
        if part is not None:
            result.append(part)
        # 从已保存片段的终点继续处理剩余文本。
        local_start = best_end
    return result


def _sub_block(
    block: _TextBlock,
    local_start: int,
    local_end: int,
) -> _TextBlock | None:
    """根据局部位置创建保留原文位置的文本块。"""

    start, end = _trim_range(block.content, local_start, local_end)
    if start >= end:
        return None
    return _TextBlock(
        content=block.content[start:end],
        start=block.start + start,
        end=block.start + end,
        heading_path=block.heading_path,
        section_index=block.section_index,
    )


def _tail_overlap(
    blocks: list[_TextBlock],
    overlap_tokens: int,
) -> list[_TextBlock]:
    """取前一分块末尾不超过重叠上限的内容，作为下一分块的开头。"""

    if overlap_tokens == 0:
        return []
    kept: list[_TextBlock] = []
    kept_tokens = 0
    # 倒序选择可优先保留最靠近分块边界的内容。
    for block in reversed(blocks):
        block_tokens = _approx_token_len(block.content)
        if kept_tokens + block_tokens > overlap_tokens:
            break
        kept.append(block)
        kept_tokens += block_tokens
    return list(reversed(kept))


def _trim_range(text: str, start: int, end: int) -> tuple[int, int]:
    """移除范围两端空白，同时保持相对于原文本的位置。"""

    while start < end and text[start].isspace():
        start += 1
    while end > start and text[end - 1].isspace():
        end -= 1
    return start, end


def _approx_token_len(text: str) -> int:
    """近似计算中英文混合文本的 Token 数量。"""

    cjk_count = sum(1 for character in text if _is_cjk(character))
    non_cjk = "".join(
        " " if _is_cjk(character) else character
        for character in text
    )
    other_tokens = re.findall(r"[A-Za-z0-9_]+|[^\sA-Za-z0-9_]", non_cjk)
    return cjk_count + len(other_tokens)


def _is_cjk(character: str) -> bool:
    """判断字符是否属于常见中日韩文字范围。"""

    code = ord(character)
    return (
        0x4E00 <= code <= 0x9FFF
        or 0x3400 <= code <= 0x4DBF
        or 0x20000 <= code <= 0x2A6DF
        or 0x2A700 <= code <= 0x2B73F
        or 0x2B740 <= code <= 0x2B81F
        or 0x2B820 <= code <= 0x2CEAF
        or 0xF900 <= code <= 0xFAFF
    )
