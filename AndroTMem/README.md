# AndroTMem

本目录保留原项目的必要推理与评测代码、678 个训练任务与 291 个测试任务的数据和截图，以及 291-task 最终结果。

## 文件说明

- `evaluation/`：v1 raw 推理及 AMS/TCR 评测代码。
- `data/merged_anno.jsonl`：训练集与测试集并集，共 969 个任务、31092 步。
- `data/selected_291.jsonl`：指定的 291 个测试任务，共 9586 步。
- `data/images/`：训练集与测试集共同引用的 10596 张唯一截图，缺失 0。
- `results/gpt-5.6-sol_v1.jsonl`：昨天得到并清理后的 291-task 结果，共 9586 条成功记录。
- `EVAL_RESULT.md`：291-task 结果摘要。

## 安装依赖

```bash
/home/czb/.conda/envs/egolink/bin/pip install -r /data/zhiwen.wang/paper_reproduction/AndroTMem/Egotwin_original_dataset/AndroTMem/evaluation/requirements.txt
```

## 原样复现昨天的 291-task 流程

```bash
source /home/czb/.conda/envs/egolink/etc/conda/activate.d/env_vars.sh
cd /data/zhiwen.wang/paper_reproduction/AndroTMem/Egotwin_original_dataset/AndroTMem/evaluation

/home/czb/.conda/envs/egolink/bin/python run_eval.py \
  --backend gpt4o \
  --version v1 \
  --workers 10 \
  --input /data/zhiwen.wang/paper_reproduction/AndroTMem/Egotwin_original_dataset/AndroTMem/data/selected_291.jsonl \
  --output /data/zhiwen.wang/paper_reproduction/AndroTMem/Egotwin_original_dataset/AndroTMem/outputs/gpt_5_6_sol_raw_selected
```

该命令通过 XJY 调用 `gpt-5.6-sol`，使用 v1 raw 全部动作历史、10 并发和断点续跑；再次执行同一命令会跳过成功步骤并重跑失败步骤。

## 运行训练集与测试集并集

```bash
source /home/czb/.conda/envs/egolink/etc/conda/activate.d/env_vars.sh
cd /data/zhiwen.wang/paper_reproduction/AndroTMem/Egotwin_original_dataset/AndroTMem/evaluation

/home/czb/.conda/envs/egolink/bin/python run_eval.py \
  --backend gpt4o \
  --version v1 \
  --workers 10 \
  --input /data/zhiwen.wang/paper_reproduction/AndroTMem/Egotwin_original_dataset/AndroTMem/data/merged_anno.jsonl \
  --output /data/zhiwen.wang/paper_reproduction/AndroTMem/Egotwin_original_dataset/AndroTMem/outputs/gpt_5_6_sol_raw_merged
```

## 评测昨天的结果

```bash
cd /data/zhiwen.wang/paper_reproduction/AndroTMem/Egotwin_original_dataset/AndroTMem/evaluation

/home/czb/.conda/envs/egolink/bin/python evaluate_predictions.py \
  --pred /data/zhiwen.wang/paper_reproduction/AndroTMem/Egotwin_original_dataset/AndroTMem/results/gpt-5.6-sol_v1.jsonl \
  --gt /data/zhiwen.wang/paper_reproduction/AndroTMem/Egotwin_original_dataset/AndroTMem/data/selected_291.jsonl
```

已验证结果为 AMS `0.4640`、TCR `21.99%（64/291）`。
