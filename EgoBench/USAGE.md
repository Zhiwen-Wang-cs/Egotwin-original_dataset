# EgoBench 使用说明

当前教程使用 `gpt-5.6-sol` 作为服务智能体，并通过 `image_base64` 模式将视频按每秒一帧转换为图片输入。模拟用户和服务智能体分别调用独立的 OpenAI 兼容接口。

以下命令默认在 `/path/to/code-project/EgoBench/` 目录中执行。
`<dataset_project_path>` 和 `<code_project_path>` 分别表示两个项目的本地根目录。

## 准备数据

```bash
mkdir -p /path/to/code-project/EgoBench/scenarios/final
mkdir -p /path/to/code-project/EgoBench/scenarios/test_GT
mkdir -p /path/to/code-project/EgoBench/videos

cp -a /path/to/dataset-project/EgoBench/data/runtime/. \
  /path/to/code-project/EgoBench/scenarios/final/
cp /path/to/dataset-project/EgoBench/data/annotations/{kitchen4,order2,restaurant5,retail6,retail10}.json \
  /path/to/code-project/EgoBench/scenarios/test_GT/
cp -a /path/to/dataset-project/EgoBench/videos/. \
  /path/to/code-project/EgoBench/videos/
```

## 安装依赖

```bash
python3 -m pip install -r requirements.txt
ffmpeg -version
```

`image_base64` 模式依赖 FFmpeg；代码会每秒抽取一张 JPEG 图片并发送给服务智能体。

## 视频配置

GitHub 代码仓库不包含视频。默认 `VIDEO_MODE=url`，使用代码中已配置的视频 URL。使用复制到 Code 项目的本地视频时：

```bash
export VIDEO_MODE=local
export VIDEO_LOCAL_PATH=/path/to/code-project/EgoBench/videos
```

## API 配置

当前配置从环境变量读取模拟用户和服务智能体的 API 配置：

- `SILICON_API_KEY`：模拟用户 API 密钥。
- `SILICON_API_URL`：模拟用户 API 地址。
- `SILICON_MODEL_NAME`：模拟用户模型名称。
- `XJY_API_KEY`：GPT-5.6 Sol 服务智能体 API 密钥。
- `LLM_MAX_RETRIES`：可选，模型调用最大重试次数，默认为 `12`。
- `VIDEO_MODE`：`url`（默认）或 `local`。
- `VIDEO_LOCAL_PATH`：本地视频目录，仅在 `VIDEO_MODE=local` 时使用。

如果 Conda 环境已配置这些变量，运行前激活对应环境即可。

## 运行单个任务

```bash
python3 run/multi_agent.py \
  --scenario retail \
  --scenario_number 1 \
  --num_tasks 1,1 \
  --service_model_name gpt-5.6-sol \
  --video_model image_base64
```

结果保存在：

```text
results/gpt-5.6-sol/retail1_easy_task_1-1.json
```

## 运行完整场景

```bash
python3 run/multi_agent.py \
  --scenario retail \
  --scenario_number 1 \
  --num_tasks 0 \
  --service_model_name gpt-5.6-sol \
  --video_model image_base64
```

结果保存在：

```text
results/gpt-5.6-sol/retail1_easy_task_all.json
```

## 参数说明

- `--scenario`：支持 `retail`、`kitchen`、`restaurant` 和 `order`。
- `--scenario_number`：指定场景编号。
- `--num_tasks 0`：运行当前场景的全部任务。
- `--num_tasks 10`：运行前 10 个任务。
- `--num_tasks 5,10`：运行 task ID 5 至 10。
- `--service_model_name gpt-5.6-sol`：使用 GPT-5.6 Sol 服务智能体。
- `--video_model image_base64`：每秒抽取一张视频帧并以 Base64 图片发送。
- `--multi_agent_user`：可选，检查并纠正模拟用户回答。
- `--summary_user`：可选，压缩模拟用户的长对话历史。

当前代码没有任务级断点续跑；再次运行相同场景和任务范围会覆盖同名结果。

## 运行评测

最终评测使用 `retail6`、`retail10`、`kitchen4`、`restaurant5` 和 `order2` 中指定的 96 个任务：
当前 `gpt-5.6-sol` 复现只使用上述测试场景，未使用训练集。

```bash
cd analysis_scripts
python3 evaluate_interaction_test.py
cd ..
```

评测结果保存在 `eval_result/gpt-5.6-sol/`。已验证结果为 Joint `33.33%`（32/96）、Tool `33.33%`、Result `44.79%`。

`evaluate_interaction_test.py` 使用 `scenarios/test_GT/`，并读取不带 `_task_*` 后缀的完整结果文件。最终五个场景应使用该脚本评测。
