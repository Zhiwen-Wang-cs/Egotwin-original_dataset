# gpt-5.6-sol raw 评测结果

- 项目目录：`/data/zhiwen.wang/paper_reproduction/AndroTMem/Egotwin_original_dataset/AndroTMem`
- 输入结果：`/data/zhiwen.wang/paper_reproduction/AndroTMem/Egotwin_original_dataset/AndroTMem/results/gpt-5.6-sol_v1.jsonl`
- 推理方法：使用 `/data/zhiwen.wang/paper_reproduction/AndroTMem/Egotwin_original_dataset/AndroTMem/evaluation/run_eval.py`，通过 XJY 调用 `gpt-5.6-sol`，v1 raw 使用全部动作历史，并发数为 10。
- 评测方法：使用 `/data/zhiwen.wang/paper_reproduction/AndroTMem/Egotwin_original_dataset/AndroTMem/evaluation/evaluate_predictions.py` 评测指定的 291 个任务。
- 核心结果：AMS **0.4640**，TCR **21.99%（64/291）**。
- 完成情况：291/291 个任务、9586/9586 个步骤均已成功完成。
