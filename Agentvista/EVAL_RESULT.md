# gpt-5.6-sol relevance 评测结果

- 项目目录：`Agentvista/`
- 预测结果：`output/smoke_test/`
- 数据来源：`<dataset_project_path>/Agentvista/data/test.json`，复制到 `<code_project_path>/Agentvista/data/test.json` 后运行。
- 推理方法：使用 `run/infer.py` 通过推理端点调用 `gpt-5.6-sol`，保持 AgentVista 单路径、多图输入和每轮单工具调用流程。
- 评测方法：使用 `agents/evaluator/run_evaluation.py` 通过 XJY 调用 `gpt-5.6-sol`，以 `data/test.json` 的 209 个任务作为 GT；工具必须正常执行且对原始任务有实际贡献才算成功。
- 核心结果：AMS **0.7113**，ASR **40.19%（84/209）**。
- 完成情况：209/209 个任务、776/776 个工具动作均已完成评测，其中 552 个工具动作被判定为有效。
- 详细结果：`eval_result/gpt-5.6-sol_relevance_gt_updated/evaluation_results.jsonl`
