# AgentVista-SAGE

AgentVista-SAGE 使用 SAGE 的模型和工具基础设施复现 AgentVista 原始单路径推理流程。项目保留原始的多图输入、每轮单工具调用、工具结果回灌和 `<answer>` 结束协议，并使用当前目录已有的 SAGE evaluator 计算 AMS 与 ASR。

## 流程边界

```text
题目和原始图片
      ↓
单个 AgentVista Reasoner
      ↓
每轮最多执行第一个工具调用
      ↓
工具结果和新图片回灌同一段对话
      ↓
继续推理，直到输出 <answer>...</answer>
      ↓
现有 AgentVistaEvaluator 离线评价
```

本项目不会引入 Supervisor、Simulator、Planner、Executor、Reporter 或独立视觉智能体。原始 AgentVista 流程中的视觉理解仍由主推理模型、图片搜索和代码解释器完成。

## 目录结构

```text
agents/reasoner/          单路径推理模型和提示词
agents/evaluator/         现有评价体系，不参与在线推理
configs/                  工具非敏感配置
data/                     本地运行数据，已被 Git 忽略
run/data_loader.py        隔离运行数据和评价 GT
run/media_loader.py       多图读取、压缩和消息构造
run/tool_environment.py   任务级工具、图片和内核状态
run/tool_pipeline.py      单工具执行入口
run/infer.py              greedy 推理和批量命令行入口
tools/loader.py           SAGE ToolRegistry 绑定
tools/legacy_impl/        内置的四个原始工具实现
tools/agentvista_tools.json  四个工具的公开定义
tests/                    流程和评价回归测试
```

四个工具的实际行为保存在本项目中：

```text
tools/legacy_impl/
├── web_search.py
├── image_search.py
├── visit.py
└── code_interpreter.py
```

复用原始实现可以避免搜索结果格式、反向图片引用、Jupyter 状态和生成图片协议发生漂移；SAGE 负责工具定义、注册和统一执行。

## 数据隔离

运行入口从 `data/test.json` 读取：

- `question_id`
- `problem`
- `images`
- `domain` 和 `subdomain`

`solution` 只供离线评价使用，不会进入运行样本或模型消息。当前数据预检结果为
209 个测试任务、307 个图片引用、0 张缺图。

## 使用与评测

数据准备、安装、推理、评测和回归测试命令见 [`USAGE.md`](USAGE.md)；
已有结果见 [`EVAL_RESULT.md`](EVAL_RESULT.md)。
