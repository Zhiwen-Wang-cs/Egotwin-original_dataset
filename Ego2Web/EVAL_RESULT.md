# gpt-5.6-sol v1 评测结果

- 项目目录：`Ego2Web/`
- 预测结果：`outputs/gpt-5.6-sol_v1_task_000_499/gpt-5.6-sol_v1.jsonl`
- 数据来源：`<dataset_project_path>/Ego2Web/data/gui.jsonl`，复制到 `<code_project_path>/Ego2Web/data/gui.jsonl` 后运行；Code 项目中的 `data/` 被 Git 忽略。
- 推理方法：使用 `evaluation/run_eval.py` 通过 XJY 调用 `gpt-5.6-sol`，v1 使用全部动作历史和 compact prompt，并发数为 1。
- 评测方法：使用 `evaluation/evaluate_predictions.py`，以 `data/gui.jsonl` 中 `task_id` 为 0–499 的 500 个测试任务作为 GT。
- 核心结果：AMS **0.5095**，答案准确率 **67.00%（335/500）**，TCR **39.60%（198/500）**。
- 完成情况：500/500 个任务、2638/2638 个步骤均已成功完成。
