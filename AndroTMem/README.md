# AndroTMem

本目录提供 AndroTMem 的推理与评测代码。正式数据位于 Dataset 项目的
`AndroTMem/data/`，运行前复制到 Code 项目的 `AndroTMem/data/`。

## 文件说明

- `evaluation/`：v1 raw 推理及 AMS/TCR 评测代码。
- `data/`：本地运行数据，默认被 Git 忽略。
- `results/gpt-5.6-sol_v1.jsonl`：清理后的 291-task 结果，共 9586 条成功记录。
- `EVAL_RESULT.md`：291-task 结果摘要。

## 平台下线图片

Dataset 平台因内容策略未提供以下5张图片。为保证受影响任务可复现，Code 仓库
将它们作为数据例外保存在实际运行位置 `data/images/`：

```text
2644fb0a-e820-4237-a05d-b9bba948f063.png
541ca3a4-6dd6-474c-9c8d-17b306733cf5.png
55821738-33a2-4831-91b8-2efa828419c0.png
7a1a3095-5733-480f-933f-5d93fce54866.png
da562348-1104-4ea5-8646-18a6955b708f.png
```

其余 JSONL 和图片只保留本地副本，不提交到 Code 仓库。

安装、推理和评测命令请参阅 [`USAGE.md`](USAGE.md)。
