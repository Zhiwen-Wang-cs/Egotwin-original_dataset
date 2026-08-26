# AgentVista-SAGE 使用说明

除准备数据外，以下命令均在 `<code_project_path>/Agentvista/` 中执行。
`<dataset_project_path>` 和 `<code_project_path>` 分别表示两个项目的本地根目录。

## 准备数据

将 Dataset 项目的正式数据复制到 Code 项目。将命令中的两个 `/path/to/...`
替换为实际项目根路径。

```bash
mkdir -p /path/to/code-project/Agentvista/data
cp -a /path/to/dataset-project/Agentvista/data/. \
  /path/to/code-project/Agentvista/data/
```

## 安装依赖

```bash
python3 -m pip install -r requirements.txt
```

## API 配置

```bash
export REASONING_MODEL_NAME="gpt-5.6-sol"
export REASONING_API_KEY="YOUR_API_KEY"
export REASONING_END_POINT="https://YOUR_ENDPOINT/v1/chat/completions"

export SERPAPI_KEY="YOUR_SERPER_KEY"
export JINA_API_KEY="YOUR_JINA_KEY"
```

如果未设置 `REASONING_API_KEY` 和 `REASONING_END_POINT`，推理入口会回退读取
`XYW_API_KEY` 和 `XYW_API_URL`。使用 `ENABLED_TOOLS` 可以选择工具：

```bash
export ENABLED_TOOLS="web_search,image_search,visit,code_interpreter"
```

## 运行推理

单条冒烟测试：

```bash
python3 run/infer.py \
  --output-dir output/smoke_test \
  --max-samples 1
```

完整 209 条测试集：

```bash
python3 run/infer.py \
  --output-dir output/gpt-5.6-sol \
  --max-turns 30 \
  --skip-completed
```

也可以使用：

```bash
OUTPUT_DIR=output/gpt-5.6-sol bash run.sh
```

## 输出格式

```text
output/gpt-5.6-sol/
├── agentvista_0000/
│   ├── 0_injected_system_prompt.txt
│   ├── original_image.jpg
│   ├── traj.jsonl
│   └── metrics.json
├── results.jsonl
└── summary_metrics.json
```

`traj.jsonl` 的第一条包含 `doc_id`；工具调用包含 `tool_name`、`parameters` 和
`result`；最终回复包含完整 `<answer>` 标签。

## 运行评测

```bash
PYTHONPATH="$(pwd):$(dirname "$(pwd)")" \
python3 -m agents.evaluator.run_evaluation \
  --output-root output/gpt-5.6-sol
```

评价器默认使用 `data/test.json`，并严格要求输出任务 ID 与 GT 完全一致。
评测部分任务时，通过 `--gt-file` 提供对应的 GT 子集。

## 回归测试

```bash
PYTHONPATH="$(pwd):$(dirname "$(pwd)")" \
python3 -m unittest \
  tests.test_data_loader \
  tests.test_infer \
  tests.test_reasoner \
  tests.test_tool_loader \
  agents.evaluator.evaluator_test -v
```
