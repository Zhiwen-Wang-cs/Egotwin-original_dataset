# EgoTwin 数据集与复现代码

本目录包含三个独立的数据集与评测框架：`EgoBench`、`AndroTMem` 和 `Agentvista`。三个目录各自包含数据、推理代码、结果与评测工具。

## 整体目录

```text
Egotwin_original_dataset_Code/
├── README.md
├── EgoBench/                  # 多场景服务智能体交互评测
├── AndroTMem/                 # 移动端 GUI 智能体记忆与动作评测
└── Agentvista/                # 真实视觉场景下的多模态工具智能体评测
```

| 目录 | 主要内容 | 使用入口 |
|---|---|---|
| `EgoBench/` | 场景任务、视频、工具数据库、交互推理与评测 | [`EgoBench/使用教程.md`](EgoBench/使用教程.md) |
| `AndroTMem/` | 训练/测试 JSONL、动作推理、291-task 结果与 AMS/TCR 评测 | [`AndroTMem/使用教程.md`](AndroTMem/使用教程.md) |
| `Agentvista/` | 训练/验证 JSON、图片、视觉工具智能体推理与自动评测 | [`Agentvista/使用教程.md`](Agentvista/使用教程.md) |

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

## AgentVista 框架

```text
Agentvista/
├── datasets/
│   ├── train.json             # 142 个训练任务
│   ├── val.json               # 209 个修订后的验证任务
│   └── images/                # 两个数据集引用的494张图片
├── engine/                    # 模型调用与单任务处理流程
├── tools/                     # 网页、图片、页面访问和代码解释器工具
├── configs/                   # 工具配置
├── prompts/                   # 推理提示词
├── scripts/                   # 原始Parquet数据转换工具
├── output/                    # 任务轨迹、指标和汇总结果
├── infer.py                   # 通用推理入口
├── run.sh                     # 批量运行入口
└── 使用教程.md
```

AgentVista 使用图片和问题组成多模态任务，智能体可在推理过程中调用网页搜索、图片搜索、页面访问和代码解释器。当前本地数据包含142个训练任务和209个修订后的验证任务，共引用494张图片。每个任务单独保存完整轨迹与指标，并可根据已有任务目录断点续跑。

详细说明：[`Agentvista/README.md`](Agentvista/README.md)
