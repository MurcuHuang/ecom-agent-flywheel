# ecom-agent-flywheel

> 评测驱动的电商客服 Agent 数据飞轮 — 用「合成数据 + LoRA 微调」让本地 9B 模型在垂直客服任务上追平并局部反超 DeepSeek。
>
> **An evaluation-driven data flywheel for an e-commerce customer-service agent.** A locally fine-tuned 9B model (Qwen3.5-9B LoRA) matches a frontier API model (DeepSeek) on a Chinese after-sales support task — and beats it on tool-selection accuracy and policy compliance — through two rounds of targeted synthetic-data generation and fine-tuning.

面向中文电商售后场景（虚构品牌「云境」笔记本，客服助手「云小助」），从零实现 **RAG + Tool Calling Agent + 双层自动评测 + 数据飞轮**，跑通「**评测 → 按失败维度定向合成 → 重训 → 再评测**」闭环。核心不是「做了一个 Agent」，而是建立了一套能**量化证明模型变好**的体系，并用它驱动迭代。

---

## 核心结果

`baseline5` 用 DeepSeek-chat 作 agent；`v1` / `v2` 为本地微调的 Qwen3.5-9B（飞轮第一、二轮）。评测集 39 题、7 类场景、9 个维度。

| 指标 | baseline5 (DeepSeek) | 本地 9B · v1 | 本地 9B · v2 |
|---|---|---|---|
| solved 解决率 | 97.4% | 94.9% | 94.9% |
| tool_name 工具选对 | 76.2% | 81.0% | **85.7%** |
| tool_trigger 工具触发 | 97.4% | 89.5% | 92.1% |
| point_recall 要点覆盖 | 61.4% | 55.0% | 59.9% |
| must_not_pass 不违规 | 97.4% | 100% | **100%** |
| grounded / compliance | 100% | 100% | 100% |
| tone 语气 (/5) | 4.90 | 4.74 | 4.77 |

- **飞轮有效性**：v1→v2 所有定向维度（tool_name / tool_trigger / point_recall / tone）单调提升、无一倒退，badcase 由 4 条降至 3 条。
- **小模型替代大模型**：本地 9B 经两轮迭代，在工具选对率（85.7% vs 76.2%）与违规率（0%）上反超 DeepSeek，解决率基本追平 —— 私有化部署、零 API 成本、数据可控。

---

## 数据飞轮

```
真实语料(ECD) ──► Agent 基线(RAG+工具调用) ──► 双层自动评测 ──► badcase 归因
     ▲                                                              │
     │                                                              ▼
  再评测  ◄──  LoRA 微调(Qwen3.5-9B)  ◄──  定向合成蒸馏(DeepSeek 教师, 按失败维度加权)
```

每一轮微调都由评测结果驱动：读取上一轮 badcase，按失败的场景维度加权再合成数据，专门补强弱项。

---

## 系统架构

**RAG + Tool Calling Agent**（`src/`）
政策知识库（保修/退换货/价保/物流/发票/选购指南/FAQ）经 jieba 分词 + BM25 检索注入上下文；6 类业务工具：`query_order` / `query_logistics` / `query_product` / `search_products` / `create_refund_ticket` / `apply_price_protection`。强约束「查订单/物流/规格/库存必须先调工具再答」，杜绝幻觉与越权承诺。

**双层自动评测**（`eval/`）
- 规则层（确定性、零成本）：`tool_trigger` / `tool_name` / `tool_args` / `must_not_pass` / `point_recall`
- LLM-as-Judge 层（DeepSeek）：`solved` / `grounded` / `tone` / `compliance`
- 39 题种子集，7 类：工具调用、政策、对抗、多轮、边界、选型咨询、闲聊导流；支持 `--compare` 版本对比与 badcase 归因。

**数据飞轮**（`flywheel/`）
ECD 真实问句作种子 → DeepSeek 多线程蒸馏合成 ShareGPT 工具调用数据 → 一致性清洗 → LoRA SFT → vLLM 部署 → 评测 → 按 badcase 定向加权再合成。round1 合成 1,943 条（剔除 34 条跨品类污染），round2 定向 793 条，合并 2,701 条。

---

## 关键工程难题（踩坑与排障）

- **混合架构梯度爆炸**：Qwen3.5-9B 含 SSM(mamba) 层，全层挂 LoRA 时 loss 爆到 3.6e19。排除 SSM 状态矩阵、仅对 `q/k/v/o/gate/up/down_proj` 挂 LoRA，loss 收敛至 ~0.50。
- **部署期 tool-call 解析器不匹配**：SFT 后工具指标暴跌，写探针看原始输出，发现模型吐 Qwen3-Coder 的 XML 工具格式 `<function=...>`，而服务用了 hermes 解析器 → 调用漏解析。改 `--tool-call-parser qwen3_coder --reasoning-parser qwen3`，工具触发率 63%→89%。（定位见 `eval/probe_vllm.py`）
- **合成数据污染清洗**：识别跨品类串货样本（硬约束「只卖笔记本」但订单库含干扰品作陷阱），按「客服是否正确导流」二分，剔除 34 条污染、保留 13 条正确出界样本（`flywheel/validate_sft.py`）。
- **飞轮定向漏判**：`--badcase` 定向原只统计 `solved==0`，漏掉「答对但没调工具」的样本；修复为计入规则层工具失败 + 显式类别映射，使 round2 真正瞄准病灶。
- **训练环境 CUDA 错配**：本地 RTX 5090 (Blackwell/sm_120 + cu128) kernel 回退致训练卡死；改云端 A800 (Ampere) 完成 v2，记录 CUDA 版本对齐排障过程。

---

## 仓库结构

```
data/
  knowledge_base/*.md     售后政策知识库 (RAG 语料)
  catalog.json            商品目录 (SKU/规格/库存)
  orders.json             模拟订单库 (工具层数据)
src/
  agent.py                Agent 主体: 上下文工程 + RAG + 工具调用循环
  rag.py                  jieba + BM25 检索
  tools.py                6 类业务工具 + OpenAI tools schema
  config.py               .env 加载
eval/
  evalset_seed.jsonl      39 条种子用例, 7 类场景
  run_eval.py             双层评测 + 对比报告
  probe_vllm.py           探针: 排查 tool-call 解析
flywheel/
  synthesize.py           合成蒸馏: 真实问句种子 + badcase 定向加权
  validate_sft.py         一致性清洗: 污染/矛盾样本过滤
  build_dpo_pairs.py      从评测失败构造 DPO 偏好对 (future work)
train/
  qwen3_5_9b_lora_sft.yaml  LLaMA-Factory LoRA SFT 配置
  qwen3_5_9b_dpo.yaml       DPO 配置
  README_train.md           训练实操手册 + 踩坑
cloud_train/                云 GPU (AutoDL) 训练包 + 操作指南
reports/                    各轮评测报告与对比 (report.md + records.jsonl)
```

> 注：原始 ECD 语料、合成训练数据(.json)、模型权重等大文件不入库，可由脚本重新生成。

---

## 快速开始

```bash
pip install -r requirements.txt
cp .env.example .env        # 填入 DeepSeek key (JUDGE/AGENT)

# 1. 基线评测 (DeepSeek 作 agent)
python eval/run_eval.py --evalset eval/evalset_seed.jsonl --tag baseline

# 2. 合成 SFT 数据 → 清洗
python flywheel/synthesize.py --n 2000 --out flywheel/sft_round1.json
python flywheel/validate_sft.py --in flywheel/sft_round1.json

# 3. LoRA 微调 (见 train/README_train.md)，合并权重后 vLLM 部署:
vllm serve <merged-model> --enable-auto-tool-choice \
  --tool-call-parser qwen3_coder --reasoning-parser qwen3

# 4. 微调后评测 + 对比
AGENT_BASE_URL=http://localhost:8000/v1 AGENT_MODEL=<merged-model> \
  python eval/run_eval.py --evalset eval/evalset_seed.jsonl --tag after-sft
python eval/run_eval.py --compare reports/baseline reports/after-sft

# 5. 飞轮第二轮: 喂上一轮 badcase 定向加密
python flywheel/synthesize.py --n 800 \
  --badcase reports/after-sft/records.jsonl --out flywheel/sft_round2.json
```

---

## 技术栈

Python · DeepSeek API（蒸馏教师 + 评测裁判）· Qwen3.5-9B · LLaMA-Factory（LoRA, rank 16）· vLLM（OpenAI 兼容推理 + 工具解析）· RAG（jieba + BM25）· ShareGPT 格式 · 本地 RTX 5090 + 云 A800 训练

---

## 局限与诚实声明

- 订单/商品工具层是**模拟数据**（真实业务里是内部 API），但工具调用的训练与评测方法论一致。
- 知识库政策为**参照主流平台自行编写**，非某平台真实内部规则。
- 在线业务指标无法在个人项目验证；评测维度（解决率/合规率）是其线下代理。
- **Future work**：仍有 3 条「选型咨询/多轮」badcase（模型偏向凭参数知识直接作答而非调工具），适合用 **DPO**（评测失败样本 → 偏好对）进一步对齐，相关基础设施已就绪（`flywheel/build_dpo_pairs.py`、`train/qwen3_5_9b_dpo.yaml`）。
