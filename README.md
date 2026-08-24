# EgoTwin 复现代码

本目录包含 `EgoBench`、`AndroTMem` 和 `AgentVista` 三个基准的推理与评测代码。原始数据集统一保存在相邻的 `../Egotwin_original_dataset/` 目录中。

数据集下载：[ModelScope](https://modelscope.cn/datasets/whale12/Egotwin-original_dataset/files)

## 整体目录

```text
paper_reproduction/
├── Egotwin_original_dataset/          # 原始数据集
│   ├── EgoBench/
│   ├── AndroTMem/
│   ├── Agentvista/
│   └── splits/                       # 训练/测试标注
└── Egotwin_original_dataset_Code/     # 推理与评测代码
    ├── EgoBench/
    ├── AndroTMem/
    └── Agentvista/
```

本文档中的路径默认相对于 `Egotwin_original_dataset_Code/`，避免使用与机器绑定的绝对路径。

| 基准 | 代码目录 | 原始数据 | 使用说明 |
|---|---|---|---|
| EgoBench | `EgoBench/` | `../Egotwin_original_dataset/EgoBench/` 和 `../Egotwin_original_dataset/splits/egobench/` | [`EgoBench/USAGE.md`](EgoBench/USAGE.md) |
| AndroTMem | `AndroTMem/` | `../Egotwin_original_dataset/AndroTMem/` 和 `../Egotwin_original_dataset/splits/androtmem/` | [`AndroTMem/USAGE.md`](AndroTMem/USAGE.md) |
| AgentVista | `Agentvista/` | `../Egotwin_original_dataset/Agentvista/` 和 `../Egotwin_original_dataset/splits/agentvista/` | [`Agentvista/USAGE.md`](Agentvista/USAGE.md) |

## EgoBench 框架

```text
EgoBench/
├── scenarios/
│   ├── final/                 # 交互任务
│   └── test_GT/               # 官方评测标注
├── tools/                     # 零售、厨房、餐厅和点餐工具
├── run/                       # 多智能体交互代码
├── config/                    # 用户智能体和服务智能体配置
├── analysis_scripts/          # 评测与结果分析
├── results/                   # 推理结果
├── eval_result/               # 评测结果
├── run_all_scenarios.sh       # 批量运行入口
├── USAGE.md
└── EVAL_RESULT.md
```

EgoBench 通过场景 JSON、视频、工具和可变数据库定义多轮用户—服务智能体交互。评测同时检查工具调用和最终数据库状态。标准划分包含 219 个训练任务和 309 个测试任务。

视频不包含在 GitHub 代码仓库中；可使用默认视频 URL，或从 ModelScope 数据目录读取本地视频。

原始框架说明：[`EgoBench/README.md`](EgoBench/README.md)

## AndroTMem 框架

```text
AndroTMem/
├── data/
│   ├── merged_anno.jsonl       # 678 个训练任务 + 291 个测试任务
│   └── selected_291.jsonl      # 291-task 测试子集
├── evaluation/
│   ├── backends/               # 模型后端
│   ├── configs/                # 模型、图片和输出配置
│   ├── run_eval.py             # 推理入口
│   └── evaluate_predictions.py # AMS/TCR 评测入口
├── results/                   # 已完成的 291-task 预测结果
├── USAGE.md
└── EVAL_RESULT.md
```

代码仓库包含 JSONL 标注，但不包含截图。每个步骤通过 `image_name` 关联 ModelScope 数据集中的截图。评测指标为动作匹配分数 AMS 和任务完成率 TCR。

## AgentVista 框架

```text
Agentvista/
├── engine/                    # 模型调用与单任务处理
├── tools/                     # 网页、图片、页面访问和代码工具
├── configs/                   # 工具配置
├── prompts/                   # 推理提示词
├── infer.py                   # 推理入口
├── run.sh                     # 批量运行入口
└── USAGE.md
```

请直接使用 ModelScope 数据目录中的文件：

```text
../Egotwin_original_dataset/splits/agentvista/train/train.json
../Egotwin_original_dataset/splits/agentvista/test/val.json
../Egotwin_original_dataset/Agentvista/dataset/images/
```

从 `Agentvista/` 目录运行时，上述路径以 `../../Egotwin_original_dataset/` 开头。`USAGE.md` 已直接使用这些统一路径，无需复制数据。

原始框架说明：[`Agentvista/README.md`](Agentvista/README.md)
