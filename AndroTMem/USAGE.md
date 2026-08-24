# AndroTMem 通用使用教程

当前目录提供可用的 `gpt4o` 后端，通过 OpenAI 兼容接口调用模型。CLI 中保留了 `qwen` 选项，但当前版本未包含对应的 `qwen.py` 和 `qwen_cfg.py`，因此本教程只介绍 `gpt4o` 后端。

以下命令默认在 `Egotwin_original_dataset_Code/AndroTMem/` 目录中执行。

## 安装依赖

```bash
python -m pip install -r evaluation/requirements.txt
```

## API 配置

`evaluation/configs/gpt4o_cfg.py` 从环境变量读取 `XJY_API_URL` 和 `XJY_API_KEY`。请手动设置这两个变量，或激活已包含它们的环境。

## 截图配置

GitHub 代码仓库不包含截图。如果 ModelScope 数据集与代码仓库位于同一根目录，可在新鲜克隆的代码仓库中创建软链接：

```bash
ln -s ../../../Egotwin_original_dataset/AndroTMem/data/AndroTMem-Bench/images data/images
```

ModelScope 当前提供 10,591 张截图；另有 5 张因平台内容策略下线。

## 运行 291 个测试任务

```bash
python evaluation/run_eval.py \
  --backend gpt4o \
  --version v1 \
  --workers 10 \
  --input data/selected_291.jsonl \
  --output outputs/gpt_5_6_sol_raw_selected
```

该命令使用 v1 raw 完整动作历史和 10 并发。结果按步骤追加写入 JSONL；再次执行同一命令时，已成功的步骤会跳过，失败步骤会重新运行。

## 运行训练集和测试集并集

```bash
python evaluation/run_eval.py \
  --backend gpt4o \
  --version v1 \
  --workers 10 \
  --input data/merged_anno.jsonl \
  --output outputs/gpt_5_6_sol_raw_merged
```

## 参数说明

- `--backend gpt4o`：使用 OpenAI 兼容接口，配置位于 `evaluation/configs/gpt4o_cfg.py`。
- `--version`：支持 `v1`（完整动作历史）、`v2`（上一步摘要）和 `v3`（里程碑）。
- `--workers`：并发数。
- `--input`：待推理的 JSONL 数据集。
- `--output`：结果输出目录。

输入数据通过 `image_name` 引用 `data/images/` 中的截图。如需改用其他图片目录，请修改 `evaluation/configs/gpt4o_cfg.py` 中的 `image_base_path`。

## 评测已有结果

```bash
python evaluation/evaluate_predictions.py \
  --pred results/gpt-5.6-sol_v1.jsonl \
  --gt data/selected_291.jsonl
```

已验证的 291-task 结果为 AMS `0.4640`、TCR `21.99%`（64/291）。
