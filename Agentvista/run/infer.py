"""使用 SAGE 工具体系运行原始 AgentVista 单路径推理流程。"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from pathlib import Path
from typing import Any

import yaml
from tqdm import tqdm


PROJECT_ROOT = Path(__file__).resolve().parents[1]
WORKSPACE_ROOT = PROJECT_ROOT.parent
for path in (PROJECT_ROOT, WORKSPACE_ROOT):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

from agents.reasoner.config import create_reasoning_llm
from agents.reasoner.prompts import REASONER_SYSTEM_PROMPT
from agents.reasoner.reasoner import AgentVistaReasoner
from run.data_loader import load_runtime_samples, validate_images
from run.media_loader import estimate_tokens, load_initial_context
from run.state import TaskState
from run.tool_environment import ToolEnvironment
from run.tool_pipeline import run_tool_pipeline
from tools.loader import load_tool_registry


DEFAULT_SOURCE_PATH = PROJECT_ROOT / "data" / "test.json"
DEFAULT_IMAGE_FOLDER = PROJECT_ROOT / "data" / "images"
DEFAULT_TOOL_CONFIG_PATH = PROJECT_ROOT / "configs" / "tool_configs.yaml"


def _append_event(save_dir: Path, event: dict[str, Any]) -> None:
    """向当前任务轨迹追加一条 JSON 记录。"""

    save_dir.mkdir(parents=True, exist_ok=True)
    with (save_dir / "traj.jsonl").open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(event, ensure_ascii=False, default=str) + "\n")


def _extract_answer(text: str) -> str | None:
    """从普通模型文本中读取最后一个完整 answer 标签。"""

    matches = re.findall(
        r"<answer>\s*(.*?)\s*</answer>",
        text,
        flags=re.DOTALL | re.IGNORECASE,
    )
    return matches[-1].strip() if matches else None


def _enabled_tools() -> list[str] | None:
    """读取与原始入口兼容的 ENABLED_TOOLS 环境变量。"""

    value = os.environ.get("ENABLED_TOOLS", "").strip()
    if not value:
        return None
    return [item.strip() for item in value.split(",") if item.strip()]


def _load_tool_configs(path: Path) -> dict[str, Any]:
    """读取工具配置并保证顶层结果为对象。"""

    data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    if not isinstance(data, dict):
        raise ValueError("工具配置必须是 YAML 对象。")
    return data


def _is_completed(save_dir: Path) -> bool:
    """检查现有轨迹是否已经包含最终答案。"""

    path = save_dir / "traj.jsonl"
    if not path.is_file():
        return False
    return _extract_answer(path.read_text(encoding="utf-8")) is not None


def run_sample(
    sample: dict[str, Any],
    args: argparse.Namespace,
    tool_configs: dict[str, Any],
) -> dict[str, Any]:
    """运行一个任务并返回不含评价 GT 的推理结果。"""

    task_id = str(sample["question_id"])
    save_dir = args.output_dir / task_id
    save_dir.mkdir(parents=True, exist_ok=True)
    trajectory_path = save_dir / "traj.jsonl"
    if trajectory_path.exists():
        trajectory_path.unlink()

    question, image_map, user_content, history_text = load_initial_context(
        sample=sample,
        image_folder=args.image_folder,
        save_dir=save_dir,
        max_pixels=args.max_pixels,
        min_pixels=args.min_pixels,
    )
    messages = [
        {"role": "system", "content": REASONER_SYSTEM_PROMPT},
        {"role": "user", "content": user_content},
    ]
    state = TaskState(
        task_id=task_id,
        question=question,
        messages=messages,
        image_map=image_map,
        estimated_tokens=estimate_tokens(REASONER_SYSTEM_PROMPT + question),
        conversation_history=[
            {"role": "system", "content": REASONER_SYSTEM_PROMPT},
            {"role": "user", "content": history_text},
        ],
    )
    _append_event(save_dir, {"doc_id": task_id, "initial_prompt": sample["problem"]})
    (save_dir / "0_injected_system_prompt.txt").write_text(
        REASONER_SYSTEM_PROMPT, encoding="utf-8"
    )

    reasoner = AgentVistaReasoner(
        create_reasoning_llm(
            max_output_tokens=args.max_completion_tokens,
            temperature=args.temperature,
            top_p=args.top_p,
        )
    )
    environment = ToolEnvironment(
        state=state,
        save_dir=save_dir,
        tool_configs=tool_configs,
        max_pixels=args.max_pixels,
        min_pixels=args.min_pixels,
        web_search_max_calls=args.web_search_max_calls,
        image_search_max_calls=args.image_search_max_calls,
    )
    registry = load_tool_registry(environment, enabled_tools=_enabled_tools())
    tool_definitions = registry.get_definitions()
    tool_calls_count = 0

    try:
        for turn in range(args.max_turns):
            state.turn = turn
            if len(state.image_map) >= args.max_images:
                state.stop_reason = "max_images"
                break
            if state.estimated_tokens >= args.max_total_tokens - args.max_completion_tokens:
                state.stop_reason = "max_tokens"
                break

            response, assistant_message = reasoner.step(
                state.messages,
                tool_definitions,
            )
            state.messages.append(assistant_message)
            state.conversation_history.append(
                {"role": "assistant", "content": response.text}
            )
            display_text = response.text
            if response.tool_calls:
                display_text = (
                    f"{display_text}\n\n[Calling tools: {response.tool_calls[0].name}]"
                ).strip()
            _append_event(
                save_dir,
                {"turn_idx": turn, "text_output": display_text},
            )
            state.estimated_tokens += estimate_tokens(response.text)

            if response.tool_calls:
                execution, feedback_messages = run_tool_pipeline(
                    registry=registry,
                    environment=environment,
                    tool_call=response.tool_calls[0],
                )
                tool_calls_count += 1
                _append_event(
                    save_dir,
                    {
                        "turn_idx": turn,
                        "tool_call": {
                            "tool_name": execution.tool_name,
                            "parameters": execution.parameters,
                            "result": execution.result,
                        },
                    },
                )
                state.messages.extend(feedback_messages)
                feedback_text = json.dumps(
                    execution.processed_result,
                    ensure_ascii=False,
                    default=str,
                )
                state.conversation_history.append(
                    {"role": "tool", "content": feedback_text}
                )
                state.estimated_tokens += estimate_tokens(feedback_text)
                continue

            answer = _extract_answer(response.text)
            if answer is not None:
                state.final_answer = answer
                state.stop_reason = "answered"
            else:
                state.stop_reason = "unparseable_response"
            break
        else:
            state.stop_reason = "max_turns"
    except Exception as exc:
        state.stop_reason = "runtime_error"
        _append_event(
            save_dir,
            {
                "turn_idx": state.turn,
                "text_output": f"Error: {exc}",
                "error": str(exc),
            },
        )
    finally:
        environment.close()

    result = {
        "question_id": task_id,
        "prompt": question,
        "final_answer": state.final_answer or "",
        "conversation_history": state.conversation_history,
        "stop_reason": state.stop_reason,
        "tool_calls_count": tool_calls_count,
        "input_tokens": reasoner.input_tokens,
        "output_tokens": reasoner.output_tokens,
    }
    (save_dir / "metrics.json").write_text(
        json.dumps(
            {
                "stop_reason": state.stop_reason,
                "tool_calls_count": tool_calls_count,
                "input_tokens": reasoner.input_tokens,
                "output_tokens": reasoner.output_tokens,
            },
            ensure_ascii=False,
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    return result


def run(args: argparse.Namespace) -> dict[str, Any]:
    """批量运行选中的任务并保存推理汇总。"""

    samples = load_runtime_samples(args.input_file)
    if args.max_samples is not None and args.max_samples > 0:
        samples = samples[: args.max_samples]
    validate_images(samples, args.image_folder)
    args.output_dir.mkdir(parents=True, exist_ok=True)
    tool_configs = _load_tool_configs(args.tool_config_path)

    results = []
    skipped = 0
    for sample in tqdm(samples, desc="AgentVista-SAGE"):
        save_dir = args.output_dir / str(sample["question_id"])
        if args.skip_completed and _is_completed(save_dir):
            skipped += 1
            continue
        results.append(run_sample(sample, args, tool_configs))

    with (args.output_dir / "results.jsonl").open("w", encoding="utf-8") as handle:
        for result in results:
            handle.write(json.dumps(result, ensure_ascii=False, default=str) + "\n")
    summary = {
        "model": os.environ.get("REASONING_MODEL_NAME", ""),
        "completed_this_run": len(results),
        "skipped": skipped,
        "answered": sum(result["stop_reason"] == "answered" for result in results),
        "tool_calls": sum(result["tool_calls_count"] for result in results),
        "input_tokens": sum(result["input_tokens"] for result in results),
        "output_tokens": sum(result["output_tokens"] for result in results),
    }
    (args.output_dir / "summary_metrics.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    return summary


def build_parser() -> argparse.ArgumentParser:
    """创建与原始 AgentVista 主要参数兼容的命令行解析器。"""

    parser = argparse.ArgumentParser(description="运行 AgentVista-SAGE 推理")
    parser.add_argument("--input-file", type=Path, default=DEFAULT_SOURCE_PATH)
    parser.add_argument("--image-folder", type=Path, default=DEFAULT_IMAGE_FOLDER)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--tool-config-path", type=Path, default=DEFAULT_TOOL_CONFIG_PATH)
    parser.add_argument("--skip-completed", action="store_true")
    parser.add_argument("--max-samples", type=int, default=None)
    parser.add_argument("--temperature", type=float, default=0.0)
    parser.add_argument("--top-p", type=float, default=1.0)
    parser.add_argument("--max-completion-tokens", type=int, default=8192)
    parser.add_argument("--max-turns", type=int, default=16)
    parser.add_argument("--max-images", type=int, default=16)
    parser.add_argument("--max-total-tokens", type=int, default=65536)
    parser.add_argument("--max-pixels", type=int, default=2000000)
    parser.add_argument("--min-pixels", type=int, default=40000)
    parser.add_argument("--image-search-max-calls", type=int, default=100)
    parser.add_argument("--web-search-max-calls", type=int, default=100)
    return parser


def main() -> None:
    """解析参数、运行批量任务并打印汇总。"""

    summary = run(build_parser().parse_args())
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
