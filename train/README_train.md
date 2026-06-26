# 训练操作手册 (本地 RTX 5090 32G)

## 1. 环境

5090 是 Blackwell 架构 (sm_120),**必须用 CUDA 12.8+ 编译的 PyTorch**,老版本会报
`no kernel image is available`。Windows 上强烈建议在 WSL2 (Ubuntu) 里训练:

```bash
# WSL2 内
pip install torch --index-url https://download.pytorch.org/whl/cu128
python -c "import torch; print(torch.cuda.get_device_name(0))"   # 应输出 RTX 5090
git clone https://github.com/hiyouga/LLaMA-Factory.git
cd LLaMA-Factory && pip install -e ".[torch,metrics]" --no-deps; pip install -e ".[metrics]"
```

32G 显存比 4090 宽裕:可以把 `per_device_train_batch_size` 提到 4、`cutoff_len` 提到 4096,
备用方案:若想卷更强底座,可用 QLoRA 训 Qwen3.6-35B-A3B(4bit 约 20G 显存,LLaMA-Factory 加 quantization_bit: 4),但部署评测更麻烦,首轮不建议。
备选:若 5090 装 vLLM/PyTorch 遇到兼容性问题卡住超过半天,AutoDL 租 4090 (~¥2/时) 是最省时间的逃生通道。

## 2. 注册数据集

把 `flywheel/sft_round1.json`(以及后续 round2 / dpo_pairs)上传到 LLaMA-Factory/data/,
在 `data/dataset_info.json` 中加入:

```json
"ecom_cs_sft": {
  "file_name": "sft_round1.json",
  "formatting": "sharegpt",
  "columns": {"messages": "conversations", "system": "system", "tools": "tools"}
},
"ecom_cs_dpo": {
  "file_name": "dpo_pairs.json",
  "formatting": "sharegpt",
  "ranking": true,
  "columns": {"messages": "conversations", "chosen": "chosen", "rejected": "rejected"}
}
```

## 3. 训练与合并

```bash
llamafactory-cli train train/qwen3_5_9b_lora_sft.yaml
# 合并 LoRA 便于 vLLM 部署
llamafactory-cli export --model_name_or_path Qwen/Qwen3.5-9B \
  --adapter_name_or_path saves/qwen3.5-9b-ecom-cs-lora \
  --template qwen3 --export_dir models/qwen3.5-9b-ecom-cs
```

## 4. vLLM 起服务 → 跑评测

```bash
pip install vllm
vllm serve models/qwen3.5-9b-ecom-cs --port 8000 --enable-auto-tool-choice --tool-call-parser hermes
# 另一终端,回到本项目目录:
AGENT_MODEL=models/qwen3.5-9b-ecom-cs python eval/run_eval.py --evalset eval/evalset.jsonl --tag after-sft
python eval/run_eval.py --compare reports/baseline reports/after-sft
```

## 5. 常见坑

- 5090 报 `no kernel image is available` / `sm_120 not supported`: PyTorch 或 vLLM 不是 cu128 版,重装 `--index-url https://download.pytorch.org/whl/cu128`;vLLM 用最新版。
- Windows 原生跑 vLLM 不支持,务必在 WSL2 内。
- 显存不够: cutoff_len 降到 1536,batch_size=1,加大梯度累积。
- 训完效果反而差: 大概率合成数据里有错误样本(教师编造工具返回),先抽 50 条人工检查,再用规则脚本过滤工具返回与 orders.json 不一致的样本。
- vLLM 工具调用不触发: 确认起服务时带 --enable-auto-tool-choice,template 用 qwen3。
- 微调后通用能力衰退: 在 SFT 数据里掺 10-20% 通用对话数据(如 BelleGroup 数据)。
