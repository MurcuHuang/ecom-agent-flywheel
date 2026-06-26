# v2 训练 — 从现在到出结果的完整清单

分 6 个阶段：A 云上训练 → B 下载+关机 → C 本地合并 → D 本地起服务 → E 本地评测 → F 看结果。
**云上只做 A、B；C–F 全在本地**（本地 vLLM 已验证能正常跑）。

---

## 阶段 A：云上训练（约 30–60 分钟）

在 AutoDL 终端：

```bash
cd /root/autodl-tmp          # 或你放三个文件的目录
bash run_cloud.sh
```

会依次跑 4 步：拉 LLaMA-Factory → 装依赖（含 fast-path 库）→ 注册数据集 → 下基座 + 训练。

**正常的样子**：
- 出现进度条 `x/444`，A800 上应是**个位数秒/步**（不是本地那种 40–140s）。
- 第 100/200/300/400 步会存档 + eval，A800 显存够，不会再 OOM。
- 最后打印 `✅ 训练完成! adapter 在: .../saves/qwen3.5-9b-ecom-cs-v2-lora/`。

**若卡住/报错**：截图或贴日志给我。基座下载慢是正常的（18GB），训练本身才是重点。

---

## 阶段 B：下载 adapter + 关机（云上）

训完，先把 adapter 打包（目录直接下载不方便，先压缩）：

```bash
cd /root/autodl-tmp/LLaMA-Factory/saves
tar czf v2-lora.tar.gz qwen3.5-9b-ecom-cs-v2-lora
ls -lh v2-lora.tar.gz        # 约 100MB 出头
```

然后在 JupyterLab 左侧文件区找到 `v2-lora.tar.gz`（路径 `autodl-tmp/LLaMA-Factory/saves/`），**右键 → Download** 下到本地。

下载完成后，**回 AutoDL 控制台点「关机」**（按量计费，不关一直扣钱！）。

---

## 阶段 C：本地合并权重（WSL2）

把下载的 `v2-lora.tar.gz` 解压到本地 LLaMA-Factory 的 saves 目录：

```bash
# 假设下载到了 Windows 的 Downloads, 在 WSL2 里:
mkdir -p ~/LLaMA-Factory/saves
tar xzf /mnt/c/Users/你的用户名/Downloads/v2-lora.tar.gz -C ~/LLaMA-Factory/saves/
ls ~/LLaMA-Factory/saves/qwen3.5-9b-ecom-cs-v2-lora/   # 应看到 adapter_model.safetensors
```

合并 LoRA 到完整模型（基座你本地已缓存）：

```bash
source ~/train-env/bin/activate
cd ~/LLaMA-Factory
llamafactory-cli export \
  --model_name_or_path Qwen/Qwen3.5-9B \
  --adapter_name_or_path ~/LLaMA-Factory/saves/qwen3.5-9b-ecom-cs-v2-lora \
  --template qwen3 \
  --export_dir ~/LLaMA-Factory/models/qwen3.5-9b-ecom-cs-v2
```

完成后 `~/LLaMA-Factory/models/qwen3.5-9b-ecom-cs-v2/` 里有完整模型权重。

---

## 阶段 D：本地起 vLLM(v2)（留着这个终端别关）

```bash
export LD_LIBRARY_PATH=/home/yuhao/train-env/lib/python3.12/site-packages/nvidia/cu13/lib:$LD_LIBRARY_PATH
VLLM_USE_FLASHINFER_SAMPLER=0 VLLM_MEMORY_PROFILER_ESTIMATE_CUDAGRAPHS=0 \
vllm serve ~/LLaMA-Factory/models/qwen3.5-9b-ecom-cs-v2 \
  --port 8000 --enable-auto-tool-choice \
  --tool-call-parser qwen3_coder --reasoning-parser qwen3 \
  --max-model-len 16384 --gpu-memory-utilization 0.90
```

等到刷出 `Application startup complete` 即就绪。
（解析器一定要 `qwen3_coder`，这是之前修好的关键，别用回 hermes。）

---

## 阶段 E：本地评测 + 对比（另开一个终端）

```bash
source ~/train-env/bin/activate
cd /mnt/c/AI/ai\ agent/ecom-agent-flywheel

AGENT_BASE_URL=http://localhost:8000/v1 AGENT_API_KEY=dummy \
AGENT_MODEL=/home/yuhao/LLaMA-Factory/models/qwen3.5-9b-ecom-cs-v2 \
python eval/run_eval.py --evalset eval/evalset_seed.jsonl --tag after-sft-v2

python eval/run_eval.py --compare reports/baseline5 reports/after-sft-v2
python eval/run_eval.py --compare reports/after-sft-fixed reports/after-sft-v2
```

两个对比分别看：v2 对 DeepSeek 基线、v2 对 round1（看 round2 加密带来的增量）。

---

## 阶段 F：看结果

把 compare 的两张表发我（或让我直接读 `reports/after-sft-v2/`）。重点看：
- 那 4 条 badcase（选型/搜索「背答案」、多轮）收掉没；
- `tool_trigger`、选型咨询维度有没有抬上去；
- `solved`、`tone` 有没有进一步靠近或反超基线。

据此决定：收尾定稿，还是再上一轮 DPO 把最后的尾巴收干净。

---

## 备忘
- 评测要改 `.env` 里 AGENT 指向本地 vLLM？不用——命令行已临时覆盖（`load_project_env` 用 setdefault 不会冲掉）。
- JUDGE 仍走 DeepSeek，需要 `.env` 里的 JUDGE_API_KEY（记得那把暴露的 key 换新）。
- 别忘了云实例**关机**。
