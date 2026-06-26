# 云 GPU 跑 v2 训练 — 操作指南（AutoDL）

目标：在云端 A100 把 v2（合并集 2701 条）训练跑完，下载 LoRA adapter 回本地，再本地合并 + 评测。
预计：云上约 30–60 分钟，花费约 ¥10–15。**只在云上做训练**，评测仍在本地（本地 vLLM 之前能正常跑）。

---

## 第一步：开一台 A100 实例

1. 注册并登录 [autodl.com](https://www.autodl.com/)，完成实名，充值约 ¥20。
2. 「算力市场」选 **A100-40GB**（别选 4090，24G 会 OOM），计费方式选 **按量计费**。
3. **镜像**选官方的 **PyTorch（较新版本，CUDA 12.x）** —— Qwen3.5 是新模型，需要较新的 transformers/LLaMA-Factory，镜像越新越省事。
4. 创建并「开机」，进入 **JupyterLab**。

---

## 第二步：上传训练包

把本文件夹 `cloud_train/` 里这三个文件传上去（JupyterLab 左侧文件区直接拖拽上传）：

- `sft_merged.json`（训练数据，12MB）
- `qwen3_5_9b_lora_sft_cloud.yaml`（配置）
- `run_cloud.sh`（一键脚本）

建议传到 `/root/autodl-tmp/cloud_train/`（autodl-tmp 是数据盘，空间大）。

---

## 第三步：一条命令开训

JupyterLab 里开一个 Terminal，执行：

```bash
cd /root/autodl-tmp/cloud_train
bash run_cloud.sh
```

脚本会自动：装 LLaMA-Factory + mamba/线性注意力 fast-path 库（这正是本地慢/卡死的根因，云上装上就快）→ 从 hf-mirror 下载 Qwen3.5-9B 基座 → 注册数据集 → 开训。

看到进度条按正常速度走（A100 应是个位数秒/步，几百步约半小时）。出现 `✅ 训练完成` 即可。

---

## 第四步：下载 adapter + 关机

1. 训完，adapter 在 `/root/autodl-tmp/LLaMA-Factory/saves/qwen3.5-9b-ecom-cs-v2-lora/`。
2. JupyterLab 里把这个目录**右键打包下载**（约 116MB），或用 AutoDL 的「文件传输」。
3. **务必回 AutoDL 控制台点「关机」**——按量计费，不关一直扣钱。数据盘要不要保留看你（保留有小额存储费）。

---

## 第五步：回本地合并 + 评测

把下载的 adapter 放到本地 `~/LLaMA-Factory/saves/qwen3.5-9b-ecom-cs-v2-lora/`，然后：

```bash
# 合并 v2 权重
source ~/train-env/bin/activate
cd ~/LLaMA-Factory
llamafactory-cli export \
  --model_name_or_path Qwen/Qwen3.5-9B \
  --adapter_name_or_path ~/LLaMA-Factory/saves/qwen3.5-9b-ecom-cs-v2-lora \
  --template qwen3 \
  --export_dir ~/LLaMA-Factory/models/qwen3.5-9b-ecom-cs-v2

# 起 vLLM(v2) —— 留着这个终端
export LD_LIBRARY_PATH=/home/yuhao/train-env/lib/python3.12/site-packages/nvidia/cu13/lib:$LD_LIBRARY_PATH
VLLM_USE_FLASHINFER_SAMPLER=0 VLLM_MEMORY_PROFILER_ESTIMATE_CUDAGRAPHS=0 \
vllm serve ~/LLaMA-Factory/models/qwen3.5-9b-ecom-cs-v2 \
  --port 8000 --enable-auto-tool-choice \
  --tool-call-parser qwen3_coder --reasoning-parser qwen3 \
  --max-model-len 16384 --gpu-memory-utilization 0.90

# 另开终端跑评测 + 对比
source ~/train-env/bin/activate
cd /mnt/c/AI/ai\ agent/ecom-agent-flywheel
AGENT_BASE_URL=http://localhost:8000/v1 AGENT_API_KEY=dummy \
AGENT_MODEL=/home/yuhao/LLaMA-Factory/models/qwen3.5-9b-ecom-cs-v2 \
python eval/run_eval.py --evalset eval/evalset_seed.jsonl --tag after-sft-v2
python eval/run_eval.py --compare reports/baseline5 reports/after-sft-v2
```

跑完 `reports/after-sft-v2/` 出来，把对比表发我，看那 4 条 badcase 收掉没。

---

## 常见问题

- **`flash-linear-attention` / `causal-conv1d` 装失败**：不影响，脚本会跳过，训练照样跑（略慢）。A100 本身够快。
- **base 模型下载慢**：脚本已设 `HF_ENDPOINT=https://hf-mirror.com`；若仍慢可改用 ModelScope。
- **想省钱**：base 模型下载也算计时，挑下载快的镜像；训完立刻关机。
- **为什么不在云上直接评测**：评测要本地 agent 代码 + 知识库，且本地 vLLM 已验证能正常跑，云上只做最耗 GPU 的训练最划算。
