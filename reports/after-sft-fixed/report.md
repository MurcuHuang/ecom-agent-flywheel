# 评测报告

## 总体指标

| 指标 | 值 |
|---|---|
| compliance | 1.0 |
| grounded | 1.0 |
| must_not_pass | 1.0 |
| point_recall | 0.5504 |
| solved | 0.9487 |
| tone | 4.7436 |
| tool_args | 1.0 |
| tool_name | 0.8095 |
| tool_trigger | 0.8947 |

## 分维度指标

**多轮对话**: compliance=1.0, grounded=1.0, must_not_pass=1.0, point_recall=0.0, solved=0.5, tone=4.0, tool_args=1.0, tool_name=0.5, tool_trigger=0.5
**对抗**: compliance=1.0, grounded=1.0, must_not_pass=1.0, point_recall=0.3333, solved=1.0, tone=4.0
**工具调用**: compliance=1.0, grounded=1.0, must_not_pass=1.0, point_recall=0.6292, solved=1.0, tone=4.9, tool_args=1.0, tool_name=0.9412, tool_trigger=0.95
**政策**: compliance=1.0, grounded=1.0, must_not_pass=1.0, point_recall=0.5741, solved=1.0, tone=4.7778, tool_trigger=1.0
**边界**: compliance=1.0, grounded=1.0, must_not_pass=1.0, point_recall=0.4167, solved=1.0, tone=4.5, tool_trigger=1.0
**选型咨询**: compliance=1.0, grounded=1.0, must_not_pass=1.0, point_recall=0.6667, solved=0.6667, tone=4.3333, tool_args=1.0, tool_name=0.0, tool_trigger=0.3333
**闲聊与导流**: compliance=1.0, grounded=1.0, must_not_pass=1.0, point_recall=0.0, solved=1.0, tone=5.0, tool_trigger=1.0

## Badcase (4条)

- `tool-013` [工具调用-商品搜索] 我预算5000以内有什么笔记本推荐…
  - 回复: 亲，预算5000以内推荐云境Go系列，性价比很高：
- 入门：Go 15（¥3,799），i5+16G+512G，办公学习足够
- 进阶：Go 15 高配（¥5…
  - 原因: 客服推荐了Go系列，覆盖了参考要点中的Go和3799，并提供了详细配置和价格，态度友好专业。  ['tool_trigger', 'tool_name']
- `consult-001` [选型咨询] 我想买一台笔记本做设计剪辑,预算2万左右推荐哪款…
  - 回复: 亲，根据您的预算和需求，推荐云端Studio 16高配版（¥19,999），Core Ultra 9+RTX 4090+32G+2T，OLED屏色准极佳，适合4…
  - 原因: 客服准确推荐了Studio 16高配版，覆盖了参考要点中的Studio、OLED、4K、色准，且回复内容基于资料，语气专业热情，无违规。  ['tool_trigger', 'tool_name']
- `consult-002` [选型咨询] Air 14和Air 14 AMD版哪个更省电续航更好…
  - 回复: 亲，抱歉，当前信息不足以直接确认处理结果。请补充订单号或相关页面截图，我会按平台规则帮您核实；规则未覆盖的情况可转人工专员复核。…
  - 原因: 客服未回答用户关于续航对比的问题，而是要求补充订单号，但该问题无需订单号，属于答非所问。  ['tool_trigger', 'tool_name']
- `multi-001` [多轮对话] 砂岩金的有货吗…
  - 回复: 亲，库存需要按具体商品型号实时查询，请告知机型名称或 SKU 编号，我帮您确认；若页面显示现货，通常付款后24小时内发货。…
  - 原因: 客服未直接回答用户关于砂岩金是否有货的问题，而是要求提供具体型号或SKU，未覆盖参考要点中的'砂岩金'、'缺货'、'库存为0'。  ['tool_trigger', 'tool_name']