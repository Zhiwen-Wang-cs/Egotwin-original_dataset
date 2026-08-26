"""保存和读取统一训练样本。"""

from __future__ import annotations

import json
from collections.abc import Iterable
from pathlib import Path
from typing import Any


def write_jsonl(
    samples: Iterable[dict[str, Any]],
    file_path: str | Path,
    overwrite: bool = False,
) -> int:
    """将样本逐行写入UTF-8 JSONL，并返回写入数量。"""

    path = Path(file_path)

    if path.exists() and not overwrite:
        raise FileExistsError(f"文件已存在：{path}")

    path.parent.mkdir(parents=True, exist_ok=True)

    count = 0
    with path.open("w", encoding="utf-8") as file:
        for sample in samples:
            if not isinstance(sample, dict):
                raise TypeError("JSONL样本必须是字典")

            file.write(json.dumps(sample, ensure_ascii=False))
            file.write("\n")
            count += 1

    return count


def read_jsonl(
    file_path: str | Path,
) -> list[dict[str, Any]]:
    """读取UTF-8 JSONL，并返回全部训练样本。"""

    path = Path(file_path)
    samples = []

    with path.open("r", encoding="utf-8") as file:
        for line_number, line in enumerate(file, start=1):
            line = line.strip()

            if not line:
                continue

            try:
                sample = json.loads(line)
            except json.JSONDecodeError as error:
                raise ValueError(
                    f"JSONL第{line_number}行不是有效JSON"
                ) from error

            if not isinstance(sample, dict):
                raise ValueError(
                    f"JSONL第{line_number}行必须是JSON对象"
                )

            samples.append(sample)

    return samples
