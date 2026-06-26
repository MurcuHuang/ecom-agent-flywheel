# EcomAgent-Flywheel: 评测驱动的电商售后客服 Agent 优化闭环

基于**真实淘宝客服语料 (ECD, 100万组多轮对话)**,构建电商售后客服 Agent,并跑通完整的数据飞轮:

```
真实数据 → Agent基线(RAG+工具调用) → 双层自动化评测 → badcase归因
     ↑                                                    ↓
  第二轮迭代  ←  LoRA微调(Qwen3.5-9B)  ←  定向合成蒸馏(DeepSeek教师)
```

核心叙事:**不是"做了一个Agent",而是建立了一套能量化证明"模型变好了"的评测体系,并用它驱动数据合成与训练迭代。**

## 真实数据来源

| 数据集 | 来源 | 用途 |
|---|---|---|
| ECD (E-commerce Dialogue Corpus) | 淘宝真实客服对话,COLING 2018 官方发布,100万 session-response 对 | 真实问句分布分析 / 评测集种子 / 合成数据风格参考 |
| JDDC (可选) | 京东客服对话,需在 jddc.jd.com 申请 | 同上,双数据源更有说服力 |

ECD 下载无需申请:`python data/download_data.py`(Google Drive,国内需代理或 AutoDL 学术加速)。

## 仓库结构

```
data/
  download_data.py        下载 ECD 真实语料
  process_ecd.py          清洗→重建对话/抽真实问句/意图分布统计
  knowledge_base/*.md     售后规则知识库 (RAG语料)
  orders.json             模拟订单库 (工具层数据)
src/
  agent.py                Agent主体: 上下文工程 + RAG + 工具调用循环
  rag.py                  BM25检索 (零GPU依赖,可升级向量检索)
  tools.py                4个业务工具 + OpenAI tools schema
eval/
  evalset_seed.jsonl      27条人工种子用例,7个评测维度
  build_evalset.py        用ECD真实问句扩充到200条 (按真实意图分布配比)
  run_eval.py             双层评测: 规则层(确定性) + LLM裁判层 + 对比报告
flywheel/
  synthesize.py           合成蒸馏: 真实问句种子 + badcase定向加密
  build_dpo_pairs.py      从评测失败样本构造DPO偏好对 (评测即Reward)
train/
  qwen3_5_9b_lora_sft.yaml  LLaMA-Factory SFT配置 (5090单卡)
  qwen3_5_9b_dpo.yaml     DPO配置 (可选加分项)
  README_train.md         AutoDL实操手册 + 踩坑指南
tests/smoke_test.py       零API冒烟测试
```

## 评测体系设计 (项目差异化核心)

**规则层**(确定性、零成本、可回归):工具触发准确率、工具名准确率、关键参数准确率、违禁话术检出(must_not)、要点召回率。

**裁判层**(LLM-as-judge, DeepSeek):solved 问题解决率、grounded 有据率(反幻觉)、tone 语气分、compliance 权限合规率。

**评测集 7 个维度**:工具调用(单步/多步/拒绝/缺参数)、政策问答、权限边界、情绪安抚、多轮指代、对抗诱导(用户给错误规则/提示注入)、闲聊导流。维度配比参照 ECD 真实意图分布(`data/processed/stats.md`)。

## 快速开始

```bash
pip install -r requirements.txt
cp .env.example .env   # 填入 DeepSeek key
python tests/smoke_test.py                 # 1. 零API验证
python data/download_data.py && python data/process_ecd.py   # 2. 真实数据
vllm serve Qwen/Qwen3.5-9B --enable-auto-tool-choice --tool-call-parser hermes  # 3. 基线模型
python eval/run_eval.py --evalset eval/evalset_seed.jsonl --tag baseline      # 4. 基线评测
python flywheel/synthesize.py --n 2000 --out flywheel/sft_round1.json         # 5. 合成数据
# 6. 训练见 train/README_train.md → 7. 重跑评测 → 8. compare 出对比数字
```

## 两周执行计划

| 天 | 任务 | 产出 |
|---|---|---|
| 1-2 | 跑通基线: 装环境、vLLM起Qwen3.5-9B、体验agent、读懂每个模块 | 可对话的Agent |
| 3-4 | 真实数据: 下载ECD、跑process_ecd、看stats.md理解真实问题分布 | 数据分析报告 |
| 5-6 | 评测: build_evalset扩到200条、人工抽检修正、跑baseline评测 | 基线指标 |
| 7-9 | 飞轮第一圈: 合成2000条、本地5090跑LoRA SFT、重新评测 | 前后对比数字 |
| 10-11 | 飞轮第二圈: badcase定向合成800条、二轮训练、再评测 | 飞轮收敛曲线 |
| 12 | (可选) DPO: build_dpo_pairs + DPO训练 | 加分项 |
| 13-14 | 收尾: 评测报告图表、README完善、整理面试叙事 | 完整GitHub仓库 |

预算:DeepSeek API 约 ¥20-40;训练用本地 RTX 5090(32G,可训 Qwen3.5-9B LoRA),环境要求见 `train/README_train.md`。

## 简历写法 (拿到数字后替换X/Y)

> **电商售后客服Agent的评测驱动优化闭环**(个人项目)
> - 基于淘宝真实客服语料(ECD, 100万组对话)分析真实业务问题分布,构建含RAG知识库与4类业务工具调用的售后客服Agent;
> - 设计"规则层+LLM裁判层"双层自动化评测体系,覆盖工具调用、反幻觉、权限合规等7个维度200条用例,评测集按真实意图分布配比;
> - 以真实问句为种子、badcase定向加密,蒸馏DeepSeek合成2800条工具调用SFT数据,LoRA微调Qwen3.5-9B,任务解决率从X%提升至Y%、工具参数准确率从X%提升至Y%;
> - 将评测失败样本自动转化为DPO偏好对完成偏好对齐,跑通"业务-模型-反馈"两轮迭代闭环。

## 面试叙事要点

1. **为什么自建评测而不用公开benchmark?** 公开榜单测不出垂直场景的工具调用与政策幻觉;离线指标要与业务指标(解决率)对齐才有意义——这正是JD里"离线评估与在线业务指标联动"。
2. **合成数据怎么保证质量?** 种子来自真实问句(分布真实)、教师带工具结果生成(行为蒸馏)、3-gram去重、规则校验工具返回一致性、人工抽检。
3. **怎么发现并修复具体短板?** 讲一个badcase故事:如基线在"用户给出错误规则"维度全军覆没→定向合成纠正类样本→该维度提升多少。
4. **为什么用BM25不用向量库?** 知识库小、规则文本术语精确、可解释、零依赖;并能说清楚什么时候该升级(块数>500、口语改写召回差)。
5. **DPO的reward从哪来?** 评测体系本身——must_not违规与judge判负即负样本,这就是"可工程化的Reward体系"。

## 诚实声明 (面试被问到要大方承认)

- 订单工具层是模拟的(真实业务里是内部API),但工具调用的训练与评测方法论完全一致。
- 知识库规则为参照主流平台政策自行编写,非某平台真实内部规则。
- "在线指标"无法在个人项目验证,但评测维度设计对齐了业务指标的代理(解决率/合规率)。
