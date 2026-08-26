# gpt-5.6-sol 评测结果

- 项目目录：`EgoBench/`
- 输入结果：`results/gpt-5.6-sol/`
- 数据来源：`<dataset_project_path>/EgoBench/data/annotations/` 中的 5 个测试 GT，复制到 `<code_project_path>/EgoBench/scenarios/test_GT/` 后评测。
- 数据范围：5 个测试场景共 309 条结果；当前复现未使用训练集。
- 推理方法：使用 `run/multi_agent.py` 调用 `gpt-5.6-sol`，并通过 `image_base64` 模式按每秒一帧输入视频。
- 评测方法：使用 `analysis_scripts/evaluate_interaction_test.py` 评测指定的 96 个任务；Joint 要求工具调用和最终数据库状态均正确。
- 核心结果：Joint **33.33%（32/96）**，Tool **33.33%**，Result **44.79%**。
- 详细结果：`eval_result/gpt-5.6-sol/summary.json`
