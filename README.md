# EgoTwin 复现代码

本项目包含 EgoBench、AndroTMem、AgentVista 和 Ego2Web 的推理与评测代码。
正式数据位于单独的 Dataset 项目。
`<dataset_project_path>` 和 `<code_project_path>` 分别表示两个项目的本地根目录，
不要假设它们的目录名称或相对位置。

运行前，按 Dataset 项目中对应 benchmark 的 README 将数据复制到 Code
项目的本地运行位置。这些本地数据默认被 Git 忽略。

## 项目导航

| Benchmark | 项目说明 | Dataset 正式数据 | 数据划分 | 使用说明 | 评测结果 |
| --- | --- | --- | --- | --- | --- |
| EgoBench | [`EgoBench/README.md`](EgoBench/README.md) | `<dataset_project_path>/EgoBench/data/` 和 `videos/` | `<dataset_project_path>/splits/egobench/README.md` | [`EgoBench/USAGE.md`](EgoBench/USAGE.md) | [`EgoBench/EVAL_RESULT.md`](EgoBench/EVAL_RESULT.md) |
| AndroTMem | [`AndroTMem/README.md`](AndroTMem/README.md) | `<dataset_project_path>/AndroTMem/data/` | `<dataset_project_path>/splits/androtmem/README.md` | [`AndroTMem/USAGE.md`](AndroTMem/USAGE.md) | [`AndroTMem/EVAL_RESULT.md`](AndroTMem/EVAL_RESULT.md) |
| AgentVista | [`Agentvista/README_CN.md`](Agentvista/README_CN.md) | `<dataset_project_path>/Agentvista/data/` | `<dataset_project_path>/splits/agentvista/README.md` | [`Agentvista/USAGE.md`](Agentvista/USAGE.md) | [`Agentvista/EVAL_RESULT.md`](Agentvista/EVAL_RESULT.md) |
| Ego2Web | [`Ego2Web/README.md`](Ego2Web/README.md) | `<dataset_project_path>/Ego2Web/data/` | `<dataset_project_path>/splits/ego2web/README.md` | [`Ego2Web/USAGE.md`](Ego2Web/USAGE.md) | [`Ego2Web/EVAL_RESULT.md`](Ego2Web/EVAL_RESULT.md) |

## 文档分工

- `README.md` 或 `README_CN.md`：项目用途、架构和实现边界。
- `USAGE.md`：数据准备、安装、推理和评测命令。
- `EVAL_RESULT.md`：已完成复现的数据范围、评测方法和核心结果。
