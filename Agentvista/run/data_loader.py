"""读取正式 AgentVista 数据，且不向推理侧传递答案。"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any


def _read_json_array(path: Path) -> list[dict[str, Any]]:
    """读取 JSON 对象数组并校验基础格式。"""

    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, list) or not all(isinstance(item, dict) for item in data):
        raise ValueError(f"{path} 必须包含 JSON 对象数组。")
    return data


def load_runtime_samples(
    source_path: Path,
) -> list[dict[str, Any]]:
    """从正式六字段数据构造不含 solution 的运行样本。"""

    source_rows = _read_json_array(source_path)
    samples = []
    seen = set()
    for row in source_rows:
        task_id = row.get("question_id")
        problem = row.get("problem")
        images = row.get("images")
        if (
            not isinstance(task_id, str)
            or not isinstance(problem, str)
            or not isinstance(images, list)
            or not all(isinstance(image, str) for image in images)
        ):
            raise ValueError("正式数据包含无效 question_id、problem 或 images。")
        if task_id in seen:
            raise ValueError(f"原始数据包含重复 task_id：{task_id}")
        seen.add(task_id)
        samples.append(
            {
                "question_id": task_id,
                "problem": problem,
                "images": images,
                "domain": row.get("domain"),
                "subdomain": row.get("subdomain"),
            }
        )
    return samples


def validate_images(samples: list[dict[str, Any]], image_folder: Path) -> None:
    """在模型调用前一次性确认全部输入图片存在。"""

    missing = [
        str(image_folder / image)
        for sample in samples
        for image in sample["images"]
        if not (image_folder / image).is_file()
    ]
    if missing:
        preview = "\n".join(missing[:10])
        raise FileNotFoundError(f"缺少 {len(missing)} 张输入图片：\n{preview}")
