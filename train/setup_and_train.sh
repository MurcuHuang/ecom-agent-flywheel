#!/bin/bash
# WSL2 一键安装 + 训练脚本 (带 venv)
set -e

PROJ_DIR="$(cd "$(dirname "$0")/.." && pwd)"
LF_DIR="$HOME/LLaMA-Factory"
VENV_DIR="$HOME/train-env"
DATA_FILE="$PROJ_DIR/flywheel/sft_round1_clean.json"   # 已过滤串货/矛盾样本

echo "=== [1/6] 检查 GPU ==="
nvidia-smi --query-gpu=name,memory.total --format=csv,noheader

echo "=== [2/6] 创建 venv ==="
python3 -m venv "$VENV_DIR"
source "$VENV_DIR/bin/activate"
pip install --upgrade pip -q

echo "=== [3/6] 安装 PyTorch (CUDA 12.8, Blackwell sm_120) ==="
pip install torch torchvision torchaudio \
    --index-url https://download.pytorch.org/whl/cu128 -q
python -c "import torch; print('CUDA:', torch.cuda.get_device_name(0))"

echo "=== [4/6] 安装 LLaMA-Factory ==="
if [ ! -d "$LF_DIR" ]; then
    git clone https://github.com/hiyouga/LLaMA-Factory.git "$LF_DIR"
fi
cd "$LF_DIR"
pip install -e ".[torch,metrics]" -q

echo "=== [5/6] 注册数据集 ==="
cp "$DATA_FILE" "$LF_DIR/data/sft_round1.json"
python3 - << PYEOF
import json
info_path = "$LF_DIR/data/dataset_info.json"
with open(info_path, encoding="utf-8") as f:
    info = json.load(f)
info["ecom_cs_sft"] = {
    "file_name": "sft_round1.json",
    "formatting": "sharegpt",
    "columns": {"messages": "conversations", "system": "system", "tools": "tools"}
}
with open(info_path, "w", encoding="utf-8") as f:
    json.dump(info, f, indent=2, ensure_ascii=False)
print("dataset_info.json 已更新")
PYEOF

echo "=== [6/6] 开始训练 ==="
cd "$LF_DIR"
llamafactory-cli train "$PROJ_DIR/train/qwen3_5_9b_lora_sft.yaml"

echo ""
echo "训练完成! 合并 LoRA 权重:"
echo "  llamafactory-cli export \\"
echo "    --model_name_or_path Qwen/Qwen3.5-9B \\"
echo "    --adapter_name_or_path $LF_DIR/saves/qwen3.5-9b-ecom-cs-lora \\"
echo "    --template qwen3 \\"
echo "    --export_dir $PROJ_DIR/models/qwen3.5-9b-ecom-cs"
