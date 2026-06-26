#!/bin/bash
set -e
HERE="$(cd "$(dirname "$0")" && pwd)"
WORK=/root/autodl-tmp
mkdir -p "$WORK"; cd "$WORK"

echo "=== [1/4] 拉取 LLaMA-Factory ==="
[ -d LLaMA-Factory ] || git clone https://github.com/hiyouga/LLaMA-Factory.git
cd LLaMA-Factory

echo "=== [2/4] 安装依赖 (含 mamba/线性注意力 fast-path 库, 这是本地慢/卡死的根因) ==="
pip install -e ".[metrics]"   # 不带 torch extra: 复用镜像自带的 CUDA13 版 PyTorch, 避免覆盖
pip install flash-linear-attention causal-conv1d || echo "[警告] fast-path 库装失败, 训练仍可跑(略慢), 不影响结果"

echo "=== [3/4] 注册数据集 ==="
cp "$HERE/sft_merged.json" data/sft_merged.json
python - <<'PY'
import json
p="data/dataset_info.json"; d=json.load(open(p))
d["ecom_cs_sft"]={"file_name":"sft_merged.json","formatting":"sharegpt",
  "columns":{"messages":"conversations","system":"system","tools":"tools"}}
json.dump(d,open(p,"w"),indent=2,ensure_ascii=False); print("registered ecom_cs_sft")
PY

echo "=== [4/4] 训练 (hf-mirror 加速 base 模型下载 ~18GB) ==="
export HF_ENDPOINT=https://hf-mirror.com
llamafactory-cli train "$HERE/qwen3_5_9b_lora_sft_cloud.yaml"

echo ""
echo "✅ 训练完成! adapter 在: $WORK/LLaMA-Factory/saves/qwen3.5-9b-ecom-cs-v2-lora/"
echo "   下载整个该目录回本地(约116MB), 然后本地合并+评测。记得回 AutoDL 控制台【关机】停止计费!"
