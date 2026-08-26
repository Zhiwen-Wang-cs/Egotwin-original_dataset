# Ego2Web

本目录使用 AndroTMem 的原始单图推理与 AMS/TCR 评测代码运行 Ego2Web 数据。
`evaluation/` 与 `../AndroTMem/evaluation/` 保持一致，只替换了数据。

## 目录结构

```text
Ego2Web/
├── data/               # 本地运行数据，已被 Git 忽略
│   ├── gui.jsonl       # 579 个任务、3108 个步骤
│   └── images/         # 4780 张图片
├── evaluation/         # AndroTMem 推理与评测代码
├── README.md
└── USAGE.md
```

`data/images/` 中，`gui.jsonl` 引用了 3108 张 trajectory 图片；目录另保留 97 张
未被最终标注引用的 trajectory 图片和 1575 张 reference 图片，供后续数据审核或
多图流程使用。

正式数据位于 `<dataset_project_path>/Ego2Web/data/`，复制到
`<code_project_path>/Ego2Web/data/` 后运行。本地 `data/` 被 Git 忽略。

当前 AndroTMem 后端每一步只读取 `steps[].image_name` 对应的 trajectory
图片；reference 图片未写入 `gui.jsonl`，原始单图流程不会使用它们。

`actionForm.bbox` 采用对应 trajectory 原图的像素坐标 `[x_min, y_min, x_max, y_max]`，点按类预测落入其四周各扩展 14% 后的区域即判定命中。

数据准备、推理和评测命令见 [`USAGE.md`](USAGE.md)；已有结果见
[`EVAL_RESULT.md`](EVAL_RESULT.md)。
