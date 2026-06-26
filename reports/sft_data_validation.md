# SFT 第一轮数据校验报告（起训前）

生成脚本：`flywheel/validate_sft.py`　|　输入：`flywheel/sft_round1.json`（1943 条）

## 结论
**1908 条通过，可起训**；剔除 35 条 → 输出 `flywheel/sft_round1_clean.json`。
剔除明细见 `flywheel/sft_round1_rejected.jsonl`（含原因 + 原样本）。

## 校验设计（贴合 synthesize.py 意图）
教师被允许编造**自洽的虚构订单号/SKU**（synthesize.py 注释明确，`validate_tool_observations` 只校验 JSON 格式、不校验取值）。
因此**不**对订单号/SKU 与 orders.json 做精确比对——那样会误杀上千条合法扩展样本。
真正有害的是另外几类，本脚本据此校验：

| 检查项 | 命中 | 处理 |
|---|---|---|
| 格式（角色顺序 / fc-obs 配对 / JSON 可解析 / 空轮） | 0 | — |
| 跨品类串货（硬约束「只卖云境笔记本」） | 34 | 剔除 |
| 样本内自相矛盾（库存=0 却说有货等） | 1 | 剔除 |

## 串货：误杀防护
含干扰品关键词（羽绒服 / 耳机 / 炸锅 / 牙刷 / 自行车…，源自 orders.json 的陷阱单）的样本共 47 条，按 gpt 是否**正确导流**二分：

- **保留 13 条**：干扰品出现在 observation，但 gpt 正确拒绝并导流（「本店只卖云境笔记本，您下错店了」）。这是宝贵的「错店订单」处理样本。
- **剔除 34 条**：gpt 把干扰品（多为儿童电动牙刷）当正常商品受理物流 / 工单，未识别出界 → 污染。

## 抽检（随机 50 条，seed=7）
- 含工具调用：42 / 50
- gpt 平均回复长度：105 字（符合 prompt「150 字内」约束）
- 越权措辞命中（保证 / 一定 / 百分百 / 马上到账…）：0

## 备注
- `setup_and_train.sh` 的 `DATA_FILE` 已切到 `sft_round1_clean.json`。
- round2 / DPO 数据合成后，重跑本脚本即可同样清洗。
