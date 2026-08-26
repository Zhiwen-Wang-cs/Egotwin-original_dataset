"""
evaluate_predictions.py — 推理结果评测脚本
evaluate_predictions.py — evaluation script for inference outputs

用法：
Usage:
  python evaluate_predictions.py --pred PATH/TO/PREDICTIONS.jsonl --gt PATH/TO/GT.jsonl
"""

import argparse
import json
from collections import defaultdict
from pathlib import Path

try:
    from .answer_evaluator import AnswerEvaluator
except ImportError:
    from answer_evaluator import AnswerEvaluator


# ================= 判定逻辑 =================
# ================= Scoring Logic =================

def is_within_expanded_bbox(px, py, bbox, expansion_rate=0.14):
    """
    坐标落点判定：原始 BBox 向四周扩大指定比例。
    Point-hit check: expand the original bbox on all sides by the given ratio.
    """
    if not bbox or len(bbox) < 4:
        return False

    try:
        px = float(px)
        py = float(py)
        x_min, y_min, x_max, y_max = [float(v) for v in bbox[:4]]
    except Exception:
        return False

    width = abs(x_max - x_min)
    height = abs(y_max - y_min)
    new_x_min = x_min - expansion_rate * width
    new_x_max = x_max + expansion_rate * width
    new_y_min = y_min - expansion_rate * height
    new_y_max = y_max + expansion_rate * height
    return new_x_min <= px <= new_x_max and new_y_min <= py <= new_y_max


def normalize_action_type(action_type: str) -> str:
    """
    归一化常见动作别名。
    Normalize common action aliases.
    """
    action_type = str(action_type).lower().strip()
    aliases = {
        "click": "tap",
        "input_text": "text",
        "type": "text",
        "terminate": "finish",
        "finish": "finish",
        "finish_task": "finish",
        "submit_answer": "finish",
    }
    return aliases.get(action_type, action_type)


def calculate_step_score(pred_action, gt_step, submit_answer_correct=None):
    """
    单步得分计算。
    Calculate the score for one step.
    """
    if not pred_action:
        return 0.0

    # 防御：如果 pred_action 是字符串，就把它当成 action 类型。
    # Defensive fallback: if pred_action is a string, treat it as the action type.
    if isinstance(pred_action, str):
        pred_action = {"action": pred_action}

    # 防御：如果是别的类型，直接 0。
    # Defensive fallback: unsupported prediction types score 0.
    if not isinstance(pred_action, dict):
        return 0.0

    gt_action_form = gt_step.get("actionForm", {})

    # 保留原始类型，便于未来的 submit_answer GT 强制要求回答。
    # Keep raw types so future submit_answer GT can require an actual answer.
    raw_p_type = str(pred_action.get("action", "")).lower().strip()
    raw_g_type = str(gt_action_form.get("action", "")).lower().strip()

    if raw_g_type == "submit_answer":
        if raw_p_type != "submit_answer":
            return 0.0
        return 1.0 if submit_answer_correct is True else 0.0

    # 缺图 AUTO_PASS 只适用于非答案动作；最终答案必须经过语义裁判。
    if pred_action.get("_credited_as_correct") is True:
        return 1.0

    # 归一化预测动作类型。
    # Normalize predicted action type.
    p_type = normalize_action_type(raw_p_type)
    g_type = normalize_action_type(raw_g_type)

    # 1. 类型不匹配。
    # 1. Action type mismatch.
    if p_type != g_type:
        return 0.0

    # 2. 文本输入。
    # 2. Text input.
    if g_type in ["text", "need_feedback"]:
        pv = str(pred_action.get("value", "")).strip().lower()
        gv = str(gt_action_form.get("value", "")).strip().lower()
        return 1.0 if pv == gv else 0.0

    # 3. 点击/长按：坐标落在扩展 BBox 内。
    # 3. Tap/long press: point must fall within the expanded bbox.
    if g_type in ["tap", "long_press", "right_click"]:
        px, py = pred_action.get("x"), pred_action.get("y")
        bbox = gt_action_form.get("bbox", [])
        if px is not None and py is not None and bbox:
            return 1.0 if is_within_expanded_bbox(px, py, bbox, 0.14) else 0.0
        return 0.0

    # 4. 滑动：只判定方向。
    # 4. Swipe: compare direction only.
    if g_type in ["swipe", "swipe_two_points"]:
        pd = str(pred_action.get("direction", "")).strip().lower()
        gd = str(gt_action_form.get("direction", "")).strip().lower()
        return 1.0 if pd == gd and pd != "" else 0.0

    # submit_answer 与现有 GT 的 finish 兼容，但必须实际返回非空答案。
    # submit_answer is compatible with existing finish GT, but must carry a non-empty answer.
    if g_type == "finish" and raw_p_type == "submit_answer":
        return 1.0 if str(pred_action.get("value", "")).strip() else 0.0

    # 5. 无参动作：类型匹配即正确。
    # 5. Parameter-free actions: matching action type is enough.
    if g_type in ["open_app", "finish", "home", "back", "capture_screen", "enter"]:
        return 1.0

    return 0.0


def load_predictions(pred_file):
    """
    加载预测文件，并保留 AUTO_PASS / 执行状态统计信息。
    Load predictions while preserving AUTO_PASS and execution-status statistics.
    """
    pred_data = defaultdict(dict)
    stats = {
        "records": 0,
        "execution_success": 0,
        "execution_error": 0,
        "auto_pass": 0,
        "parse_errors": 0,
    }

    with open(pred_file, "r", encoding="utf-8") as f:
        for line in f:
            if not line.strip():
                continue
            try:
                record = json.loads(line)
                tid = str(record["task_id"])
                sid = str(record["step_index"])
                stats["records"] += 1

                execution_status = record.get("execution_status")
                if execution_status == "success":
                    stats["execution_success"] += 1
                elif execution_status == "error":
                    stats["execution_error"] += 1

                inner = record.get("prediction", {})
                act_obj = inner.get("action", inner) if isinstance(inner, dict) else {"action": "ERROR"}

                if record.get("credited_as_correct") is True:
                    stats["auto_pass"] += 1
                    act_obj = dict(act_obj) if isinstance(act_obj, dict) else {"action": "AUTO_PASS"}
                    act_obj["_credited_as_correct"] = True
                    act_obj["_execution_status"] = execution_status
                    act_obj["_execution_message"] = record.get("execution_message", "")

                pred_data[tid][sid] = {
                    "action": act_obj,
                    "metrics": record.get("metrics", {}) if isinstance(record.get("metrics", {}), dict) else {},
                }
            except Exception:
                stats["parse_errors"] += 1

    return pred_data, stats


def empty_metrics_stats():
    """
    创建 token 和时间统计容器。
    Create a token/time metrics statistics container.
    """
    return {
        "metrics_records": 0,
        "e2e_sec_sum": 0.0,
        "ttft_sec_sum": 0.0,
        "tpot_sec_sum": 0.0,
        "prompt_tokens": 0,
        "completion_tokens": 0,
    }


def update_metrics_stats(target, metrics):
    """
    累计单条预测的 token 和时间指标。
    Accumulate token/time metrics from one prediction record.
    """
    if not isinstance(metrics, dict) or not metrics:
        return

    try:
        target["metrics_records"] += 1
        target["e2e_sec_sum"] += float(metrics.get("e2e_sec", 0) or 0)
        target["ttft_sec_sum"] += float(metrics.get("ttft_sec", 0) or 0)
        target["tpot_sec_sum"] += float(metrics.get("tpot_sec", 0) or 0)
        target["prompt_tokens"] += int(metrics.get("prompt_tokens", 0) or 0)
        target["completion_tokens"] += int(metrics.get("completion_tokens", 0) or 0)
    except Exception:
        return


def load_ground_truth(gt_file):
    """
    加载 GT 文件，支持 JSON 数组或 JSONL。
    Load the GT file, supporting either a JSON array or JSONL.
    """
    with open(gt_file, "r", encoding="utf-8") as f:
        content = f.read().strip()

    if not content:
        return []

    if content.startswith("["):
        return json.loads(content)

    tasks = []
    for line in content.splitlines():
        if line.strip():
            tasks.append(json.loads(line))
    return tasks


def get_step_uid(step):
    """
    获取 step 的主 ID，找不到显式 ID 时退回 step_index。
    Get the primary step ID, falling back to step_index when no explicit ID exists.
    """
    for key in ("step_id", "id", "uuid", "uid", "node_id"):
        value = step.get(key)
        if value is not None:
            return str(value)
    return str(step.get("step_index"))


def is_finish_anchor(step):
    """
    判断一个 step 是否是最终完成锚点。
    Decide whether a step is the final completion anchor.
    """
    for status in step.get("extra_info", {}).get("status", []):
        text = (str(status.get("content", "")) + " " + str(status.get("content_en", ""))).lower()
        if "finish" in text or "[finish]" in text:
            return True

    action = normalize_action_type(step.get("actionForm", {}).get("action", ""))
    return action == "finish"


def find_final_anchor_step(steps):
    """
    查找最终完成锚点；找不到时退回最后一步。
    Find the final completion anchor; fall back to the last step when absent.
    """
    for step in reversed(steps):
        if is_finish_anchor(step):
            return step
    return steps[-1] if steps else None


def calculate_task_tcr_success(steps, step_scores):
    """
    任务级 TCR：仅检查显式标记的关键步骤；无标记时返回 N/A。
    """
    required_steps = [step for step in steps if step.get("is_critical") is True]
    if not required_steps:
        return None, set(), set()

    required_uids = {get_step_uid(step) for step in required_steps}
    failed_required = set()
    for step in required_steps:
        uid = get_step_uid(step)
        sid = str(step.get("step_index"))
        if step_scores.get(sid, 0.0) < 1.0:
            failed_required.add(uid)

    return len(failed_required) == 0, required_uids, failed_required


def create_group_stats():
    """
    创建 AMS/TCR 分组统计容器。
    Create a grouped statistics container for AMS/TCR.
    """
    stats = {
        "tasks": 0,
        "answer_tasks": 0,
        "answer_correct": 0,
        "tcr_eligible": 0,
        "tcr_success": 0,
        "steps": 0,
        "ams_sum": 0.0,
        "required_steps": 0,
        "failed_required_steps": 0,
    }
    stats.update(empty_metrics_stats())
    return stats


def update_group_stats(
    group_dict,
    key,
    step_count,
    task_ams_sum,
    answer_correct,
    tcr_ok,
    required_uids,
    failed_required,
):
    """
    更新一个 AMS/TCR 分组。
    Update one AMS/TCR group.
    """
    target = group_dict[key]
    target["tasks"] += 1
    if answer_correct is not None:
        target["answer_tasks"] += 1
        if answer_correct:
            target["answer_correct"] += 1
    if tcr_ok is not None:
        target["tcr_eligible"] += 1
        if tcr_ok:
            target["tcr_success"] += 1
    target["steps"] += step_count
    target["ams_sum"] += task_ams_sum
    target["required_steps"] += len(required_uids)
    target["failed_required_steps"] += len(failed_required)


def merge_metrics_stats(target, source):
    """
    合并 token 和时间统计。
    Merge token/time metrics statistics.
    """
    for key in empty_metrics_stats():
        target[key] += source.get(key, 0)


def print_group_table(title, group_dict, sort_key=None, show_title=True):
    """
    打印分组统计表。
    Print a grouped statistics table.
    """
    if show_title:
        print("\n" + "=" * 25 + f" {title} " + "=" * 25)
    header = (
        f"{'Group':<25} | {'Tasks':<6} | {'AMS':<8} | "
        f"{'Answer Acc. (%)':<15} | {'TCR (%)':<8}"
    )
    print(header)
    print("-" * len(header))

    keys = list(group_dict.keys())
    if sort_key:
        keys = sorted(keys, key=sort_key)
    else:
        keys = sorted(keys, key=lambda x: group_dict[x]["tasks"], reverse=True)

    for key in keys:
        value = group_dict[key]
        ams = (value["ams_sum"] / value["steps"]) if value["steps"] else 0
        answer_accuracy = (
            (value["answer_correct"] / value["answer_tasks"]) * 100
            if value["answer_tasks"] else None
        )
        tcr = (
            (value["tcr_success"] / value["tcr_eligible"]) * 100
            if value["tcr_eligible"] else None
        )
        print(
            f"{str(key)[:25]:<25} | "
            f"{value['tasks']:<6} | "
            f"{ams:>8.4f} | "
            f"{f'{answer_accuracy:.2f}' if answer_accuracy is not None else 'N/A':>15} | "
            f"{f'{tcr:.2f}' if tcr is not None else 'N/A':>8}"
        )


def evaluate_agent(pred_file, gt_file, answer_cache=None):
    """
    执行完整评测并打印报告。
    Run the full evaluation and print the report.
    """
    print(f"\n>>> Loading predictions: {pred_file}")
    pred_data, pred_stats = load_predictions(pred_file)
    evaluated_tids = set(pred_data.keys())

    print(f">>> Prediction records:        {pred_stats['records']}")
    print(f">>> Prediction parse errors:   {pred_stats['parse_errors']}")
    print(f">>> Execution success records: {pred_stats['execution_success']}")
    print(f">>> Execution error records:   {pred_stats['execution_error']}")
    print(f">>> AUTO_PASS records:         {pred_stats['auto_pass']}")
    print(f">>> Evaluated task IDs:        {len(evaluated_tids)}")

    print(f">>> Loading ground truth: {gt_file}")
    gt_tasks = load_ground_truth(gt_file)

    g_tasks = 0
    g_steps = 0
    g_ams_sum = 0.0
    g_answer_tasks = 0
    g_answer_correct = 0
    g_tcr_eligible = 0
    g_tcr_success = 0
    g_required_steps = 0
    g_failed_required_steps = 0
    g_metrics = empty_metrics_stats()
    intent_groups = defaultdict(create_group_stats)
    length_groups = defaultdict(create_group_stats)
    length_intent_groups = defaultdict(lambda: defaultdict(create_group_stats))
    if answer_cache is None:
        pred_path = Path(pred_file)
        answer_cache = pred_path.with_suffix(".answer_judgments.jsonl")
    answer_evaluator = AnswerEvaluator(answer_cache)

    print(">>> Evaluating tasks that appear in the prediction file...")

    for task in gt_tasks:
        tid = str(task["task_id"])
        if tid not in evaluated_tids:
            continue

        steps = task.get("steps", [])
        if not steps:
            continue

        intent = task.get("primary_intent", "Unknown")
        step_count = len(steps)
        range_start = (step_count // 10) * 10
        length_range = f"{range_start}-{range_start + 9}"
        step_scores = {}
        task_ams_sum = 0.0
        task_metrics = empty_metrics_stats()
        answer_correct = None

        final_step = find_final_anchor_step(steps)
        final_action_form = final_step.get("actionForm", {}) if final_step else {}
        if str(final_action_form.get("action", "")).lower().strip() == "submit_answer":
            final_sid = str(final_step.get("step_index"))
            final_pred_record = pred_data.get(tid, {}).get(final_sid, {})
            final_pred_action = (
                final_pred_record.get("action")
                if isinstance(final_pred_record, dict)
                else final_pred_record
            )
            if not isinstance(final_pred_action, dict) or str(
                final_pred_action.get("action", "")
            ).lower().strip() != "submit_answer":
                predicted_answer = ""
            else:
                predicted_answer = str(final_pred_action.get("value", ""))

            judgment = answer_evaluator.judge(
                task_id=tid,
                instruction=task.get("instruction", ""),
                ground_truth_answer=final_action_form.get("value", ""),
                predicted_answer=predicted_answer,
            )
            answer_correct = judgment["answer_correct"]
            g_answer_tasks += 1
            if answer_correct:
                g_answer_correct += 1

        for gt_step in steps:
            sid = str(gt_step["step_index"])
            pred_record = pred_data.get(tid, {}).get(sid, {})
            pred_action = pred_record.get("action") if isinstance(pred_record, dict) else pred_record
            pred_metrics = pred_record.get("metrics", {}) if isinstance(pred_record, dict) else {}
            score = calculate_step_score(
                pred_action,
                gt_step,
                submit_answer_correct=answer_correct,
            )
            step_scores[sid] = score

            update_metrics_stats(task_metrics, pred_metrics)
            update_metrics_stats(g_metrics, pred_metrics)
            task_ams_sum += score
            g_ams_sum += score
            g_steps += 1

        tcr_ok, required_uids, failed_required = calculate_task_tcr_success(steps, step_scores)

        g_tasks += 1
        if tcr_ok is not None:
            g_tcr_eligible += 1
            if tcr_ok:
                g_tcr_success += 1
        g_required_steps += len(required_uids)
        g_failed_required_steps += len(failed_required)

        group_args = (
            step_count,
            task_ams_sum,
            answer_correct,
            tcr_ok,
            required_uids,
            failed_required,
        )
        update_group_stats(intent_groups, intent, *group_args)
        update_group_stats(length_groups, length_range, *group_args)
        update_group_stats(length_intent_groups[length_range], intent, *group_args)
        merge_metrics_stats(intent_groups[intent], task_metrics)
        merge_metrics_stats(length_groups[length_range], task_metrics)
        merge_metrics_stats(length_intent_groups[length_range][intent], task_metrics)

    print("\n" + "=" * 30 + " Global Summary " + "=" * 30)
    print(f"Evaluated Tasks:       {g_tasks}")
    print(f"Evaluated Steps:       {g_steps}")
    print(f"AMS (Action Match):    {(g_ams_sum / g_steps) if g_steps else 0:.4f}")
    print(
        "Answer Accuracy:       "
        f"{(g_answer_correct / g_answer_tasks) * 100 if g_answer_tasks else 0:.2f}%"
    )
    tcr_text = (
        f"{(g_tcr_success / g_tcr_eligible) * 100:.2f}%"
        if g_tcr_eligible else "N/A"
    )
    print(f"TCR (Task Completion): {tcr_text}")
    print(f"Answer Tasks:          {g_answer_tasks}")
    print(f"Correct Answers:       {g_answer_correct}")
    print(f"TCR Eligible Tasks:    {g_tcr_eligible}")
    print(f"TCR Success Tasks:     {g_tcr_success}")
    print(f"Required TCR Steps:    {g_required_steps}")
    print(f"Failed Required Steps: {g_failed_required_steps}")

    print_group_table("By Intent (primary_intent)", intent_groups)
    print_group_table(
        "By Task Length",
        length_groups,
        sort_key=lambda x: int(str(x).split("-")[0]),
    )

    print("\n" + "=" * 20 + " Task Length x Intent " + "=" * 20)
    sorted_ranges = sorted(length_groups.keys(), key=lambda x: int(str(x).split("-")[0]))
    global_intent_order = sorted(intent_groups.keys(), key=lambda x: intent_groups[x]["tasks"], reverse=True)
    for length_range in sorted_ranges:
        print("\n" + "-" * 10 + f" Steps Range: {length_range} " + "-" * 10)
        sub = length_intent_groups.get(length_range, {})
        ordered_sub = {}
        for intent in global_intent_order:
            if intent in sub:
                ordered_sub[intent] = sub[intent]
        for intent, value in sub.items():
            if intent not in ordered_sub:
                ordered_sub[intent] = value
        print_group_table("Task Length x Intent", ordered_sub, show_title=False)


def parse_args():
    """
    解析命令行参数。
    Parse command-line arguments.
    """
    parser = argparse.ArgumentParser(description="Evaluate Mobile GUI Agent prediction JSONL files.")
    parser.add_argument("--pred", required=True, help="Path to prediction JSONL file.")
    parser.add_argument("--gt", required=True, help="Path to ground-truth JSON or JSONL file.")
    parser.add_argument(
        "--answer-cache",
        help="Answer-judge JSONL cache. Defaults beside the prediction file.",
    )
    return parser.parse_args()


if __name__ == "__main__":
    args = parse_args()
    evaluate_agent(
        args.pred,
        args.gt,
        answer_cache=args.answer_cache,
    )
