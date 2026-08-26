# Ego2Web 使用说明

除准备数据外，以下命令均在 `<code_project_path>/Ego2Web/` 中执行。
`<dataset_project_path>` 和 `<code_project_path>` 分别表示两个项目的本地根目录。

## 准备数据

将 Dataset 项目中的正式数据复制到 Code 项目：
将命令中的两个 `/path/to/...` 替换为实际项目根路径。

```bash
mkdir -p /path/to/code-project/Ego2Web/data
cp -a /path/to/dataset-project/Ego2Web/data/. \
  /path/to/code-project/Ego2Web/data/
```

复制完成后，本地应存在 `data/gui.jsonl` 和 `data/images/`。`data/` 已被
`.gitignore` 忽略，不会提交到代码仓库。

## 安装依赖

```bash
python3 -m pip install -r evaluation/requirements.txt
```

## API 配置

```bash
export XJY_API_URL="YOUR_OPENAI_COMPATIBLE_BASE_URL"
export XJY_API_KEY="YOUR_API_KEY"
```

模型名默认使用 `evaluation/configs/gpt4o_cfg.py` 中的
`gpt-5.6-sol`。标注和图片均从本地 `data/` 读取，图片目录默认解析为
`data/images/`。

## 运行推理

```bash
python3 evaluation/run_eval.py \
  --backend gpt4o \
  --version v1 \
  --workers 2 \
  --input data/gui.jsonl \
  --output outputs/gpt4o_v1
```

结果按步骤追加写入：

```text
outputs/gpt4o_v1/gpt-5.6-sol_v1.jsonl
```

再次执行相同命令时，已成功步骤会通过 checkpoint 跳过。

## 运行评测

```bash
python3 evaluation/evaluate_predictions.py \
  --pred outputs/gpt4o_v1/gpt-5.6-sol_v1.jsonl \
  --gt data/gui.jsonl
```

评测报告只包含三个核心质量指标：

- `AMS`：逐步动作匹配率。
- `Answer Accuracy`：使用 `gpt-5.6-sol` 对 instruction、GT answer 和预测答案进行语义判定。
- `TCR`：显式 `is_critical=true` 的关键步骤全部正确。没有显式关键步骤的任务不参与 TCR，显示为 `N/A`。

答案裁判使用 `XJY_API_URL` 和 `XJY_API_KEY`，结果默认缓存到预测文件旁的
`*.answer_judgments.jsonl`。相同模型、instruction、GT 和预测答案会直接复用缓存。
也可以显式指定：

```bash
python3 evaluation/evaluate_predictions.py \
  --pred outputs/gpt4o_v1/gpt-5.6-sol_v1.jsonl \
  --gt data/gui.jsonl \
  --answer-cache outputs/gpt4o_v1/answer_judgments.jsonl
```

该流程是 AndroTMem 的离线单图动作预测，不会真实执行浏览器动作，也不会读取
`data/images/` 中保留的 reference 图片。如需让模型同时查看视频参考帧，需要另外扩展多图后端。
