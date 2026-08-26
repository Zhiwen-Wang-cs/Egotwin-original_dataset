# gpt-5.6-sol v1 raw 评测结果

- 项目目录：`AndroTMem/`
- 预测结果：`results/gpt-5.6-sol_v1.jsonl`
- 数据来源：`<dataset_project_path>/AndroTMem/data/test_anno.jsonl`，复制到 `<code_project_path>/AndroTMem/data/test_anno.jsonl` 后运行。
- 推理方法：使用 `evaluation/run_eval.py` 通过 XJY 调用 `gpt-5.6-sol`，v1 raw 使用全部动作历史，并发数为 10。
- 评测方法：使用 `evaluation/evaluate_predictions.py`，以 `data/test_anno.jsonl` 的 291 个测试任务作为 GT。
- 核心结果：AMS **0.4640**，TCR **21.99%（64/291）**。
- 完成情况：291/291 个任务、9586/9586 个步骤均已成功完成。
