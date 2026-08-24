# AndroTMem

本目录保留复现所需的推理与评测代码、JSONL 标注和 291-task 最终预测结果。截图单独保存在 ModelScope 数据集中。

## 文件说明

- `evaluation/`：v1 raw 推理及 AMS/TCR 评测代码。
- `data/merged_anno.jsonl`：训练集与测试集并集，共 969 个任务、31092 步。
- `data/selected_291.jsonl`：指定的 291 个测试任务，共 9586 步。
- `results/gpt-5.6-sol_v1.jsonl`：清理后的 291-task 结果，共 9586 条成功记录。
- `EVAL_RESULT.md`：291-task 结果摘要。

安装、推理和评测命令请参阅 [`USAGE.md`](USAGE.md)。
