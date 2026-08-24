# AgentVista 通用使用教程

以下命令默认在 `Egotwin_original_dataset_Code/Agentvista/` 目录中执行。

## 数据路径

处理好的训练/测试 JSON 和图片位于相邻的原始数据目录，而不是当前代码目录：

- `../../Egotwin_original_dataset/splits/agentvista/train/train.json`：142 个训练任务，共 187 个图片引用。
- `../../Egotwin_original_dataset/splits/agentvista/test/val.json`：209 个修订后的验证任务，共 307 个图片引用。
- `../../Egotwin_original_dataset/Agentvista/dataset/images/`：训练集和验证集使用的 494 张图片。

`val.json` 包含人工修订后的题目和 GT，可直接用于推理。如需重新转换原始 Parquet 分片，请使用新的输出路径，避免覆盖已修订数据。

## 安装依赖

```bash
python -m pip install -r requirements.txt
```

## API 配置

推理模型接口需要支持 OpenAI 兼容的 Chat Completions 格式。`REASONING_END_POINT` 应填写完整的 `/chat/completions` 地址。

```bash
export REASONING_MODEL_NAME="gpt-5.6-sol"
export REASONING_API_KEY="YOUR_API_KEY"
export REASONING_END_POINT="https://YOUR_ENDPOINT/v1/chat/completions"

export SERPAPI_KEY="YOUR_SERPER_KEY"
export JINA_API_KEY="YOUR_JINA_KEY"
```

- `REASONING_MODEL_NAME`、`REASONING_API_KEY` 和 `REASONING_END_POINT`：必填。
- `SERPAPI_KEY`：对应 Serper.dev API，用于网页搜索和图片搜索。变量名称为 `SERPAPI_KEY`，但不是 SerpApi 服务。
- `JINA_API_KEY`：可选，用于网页内容抽取的后备通道。

如需使用模型自动评分，再配置：

```bash
export VERIFIER_MODEL_NAME="YOUR_VERIFIER_MODEL"
export VERIFIER_API_KEY="YOUR_VERIFIER_API_KEY"
export VERIFIER_END_POINT="https://YOUR_ENDPOINT/v1/chat/completions"
```

未配置 verifier 时仍可正常推理，但 `accuracy_score` 不会产生有效的自动评分结果。

## 单条试运行

首次使用时，建议先用独立输出目录运行 1 个任务：

```bash
python infer.py \
  --input-file ../../Egotwin_original_dataset/splits/agentvista/test/val.json \
  --image-folder ../../Egotwin_original_dataset/Agentvista/dataset/images \
  --output-dir output/smoke_test \
  --max-samples 1 \
  --max-turns 30
```

## 完整运行验证集

```bash
python infer.py \
  --input-file ../../Egotwin_original_dataset/splits/agentvista/test/val.json \
  --image-folder ../../Egotwin_original_dataset/Agentvista/dataset/images \
  --output-dir output/gpt-5.6-sol \
  --max-turns 30 \
  --max-images 100 \
  --max-total-tokens 65536 \
  --skip-completed
```

建议不同模型使用不同的 `--output-dir`，避免断点记录和汇总文件相互覆盖。

## 使用批量脚本

`run.sh` 默认使用原始数据目录中的验证 JSON 和图片目录，并开启断点续跑：

```bash
OUTPUT_DIR=output/gpt-5.6-sol bash run.sh
```

也可以显式覆盖数据路径：

```bash
INPUT_FILE=../../Egotwin_original_dataset/splits/agentvista/test/val.json \
IMAGE_FOLDER=../../Egotwin_original_dataset/Agentvista/dataset/images \
OUTPUT_DIR=output/gpt-5.6-sol \
bash run.sh
```

`run.sh` 会在未显式设置 verifier 时复用推理 API 凭据，并默认使用 `openai/gpt-4.1` 评分。如果当前接口不支持该模型，请在运行前显式设置 `VERIFIER_MODEL_NAME`。

## 常用参数

- `--input-file`：JSON 或 JSONL 数据集路径。
- `--image-folder`：数据中 `images` 字段所引用的图片根目录。
- `--output-dir`：任务轨迹和汇总结果目录。
- `--max-samples`：只运行输入数据的前 N 条，适合冒烟测试。
- `--max-turns`：单个任务的最大推理轮数。
- `--max-images`：单个任务过程中允许保留的最大图片数。
- `--max-total-tokens`：单个任务的总 token 上限。
- `--skip-completed`：当任务目录同时存在有效 `traj.jsonl` 和 `metrics.json` 时跳过该任务。

## 输入格式

JSON 数组或 JSONL 的每个任务应包含：

```json
{
  "question_id": "agentvista_0000",
  "problem": "<image>\nQuestion text",
  "images": ["0000_00.png"],
  "solution": "Ground-truth answer"
}
```

`problem` 中的 `<image>` 占位符数量应与 `images` 列表数量一致。

## 输出位置

```text
output/gpt-5.6-sol/
├── agentvista_0000/
│   ├── traj.jsonl
│   └── metrics.json
├── results.jsonl
└── summary_metrics.json
```

- `<question_id>/traj.jsonl`：完整模型对话、工具调用和返回结果。
- `<question_id>/metrics.json`：单任务评分与分析。
- `results.jsonl`：当次命令新完成任务的聚合结果。
- `summary_metrics.json`：基于当次新完成任务计算的汇总指标。

### 断点续跑注意事项

`--skip-completed` 以每个 `<question_id>/` 目录为断点依据，但当前代码每次会用“本次新完成的任务”重写 `results.jsonl` 和 `summary_metrics.json`。因此续跑后这两个聚合文件不一定包含全部历史任务；检查单任务时应以各任务目录下的 `traj.jsonl` 和 `metrics.json` 为准。

## 安全转换原始 Parquet 数据

如确实需要重新转换 `datasets/data/` 中的 Parquet 文件，请使用新的输出路径：

```bash
python scripts/convert_agentvista_parquet.py \
  --data-dir datasets/data \
  --output-file datasets/converted_val.json \
  --image-dir datasets/converted_images
```

该命令不会覆盖原始数据目录中的修订版 `val.json` 和图片。
