# EgoTwin 数据集与复现代码

本目录包含两个独立的数据集与评测框架：`EgoBench` 和 `AndroTMem`。二者各自包含数据、推理代码、结果与评测工具。

## 整体目录

```text
Egotwin_original_dataset/
├── README.md
├── EgoBench/                  # 多场景服务智能体交互评测
└── AndroTMem/                 # 移动端 GUI 智能体记忆与动作评测
```

| 目录 | 主要内容 | 使用入口 |
|---|---|---|
| `EgoBench/` | 场景任务、视频、工具数据库、交互推理与评测 | [`EgoBench/使用教程.md`](EgoBench/使用教程.md) |
| `AndroTMem/` | 训练/测试 JSONL、动作推理、291-task 结果与 AMS/TCR 评测 | [`AndroTMem/使用教程.md`](AndroTMem/使用教程.md) |

## EgoBench 框架

```text
EgoBench/
├── scenarios/
│   ├── final/                 # 最终交互任务
│   └── test_GT/               # 官方评测标注
├── videos/                    # 场景视频
├── tools/
│   ├── retail/                # 零售工具与数据库
│   ├── kitchen/               # 厨房工具与数据库
│   ├── restaurant/            # 餐厅工具与数据库
│   └── order/                 # 点餐工具与数据库
├── run/                       # 多智能体交互推理代码
├── config/                    # 用户智能体与服务智能体配置
├── analysis_scripts/          # 评测与结果分析脚本
├── results/                   # 推理结果
├── eval_result/               # 评测结果
├── run_all_scenarios.sh       # 批量运行入口
├── 使用教程.md
└── EVAL_RESULT.md
```

EgoBench 以场景 JSON 定义任务，通过视频和场景工具完成多轮用户—服务智能体交互。结果保存为每个场景一个 JSON 文件，评测同时检查工具调用和最终数据库状态。

详细说明：[`EgoBench/README.md`](EgoBench/README.md)

## AndroTMem 框架

```text
AndroTMem/
├── data/
│   ├── merged_anno.jsonl      # 678 个训练任务 + 291 个测试任务
│   ├── selected_291.jsonl     # 本次评测使用的 291 个测试任务
│   └── images/                # 本地截图目录（由 .gitignore 排除）
├── evaluation/
│   ├── backends/              # 模型调用后端
│   ├── configs/               # 模型、图片和输出配置
│   ├── run_eval.py            # 通用推理入口
│   └── evaluate_predictions.py # AMS/TCR 评测入口
├── results/                   # 已完成的 291-task 预测结果
├── 使用教程.md
└── EVAL_RESULT.md
```

AndroTMem 使用 JSONL 保存任务；`merged_anno.jsonl` 包含 678 个训练任务和 291 个测试任务，`selected_291.jsonl` 单独保存测试集。每一步通过 `image_name` 关联本地 `data/images/` 截图目录，该媒体目录不会上传 GitHub。推理结果同样保存为 JSONL，评测指标为动作匹配分数 AMS 和任务完成率 TCR。

详细说明：[`AndroTMem/README.md`](AndroTMem/README.md)
