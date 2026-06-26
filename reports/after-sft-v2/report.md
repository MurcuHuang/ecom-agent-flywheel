# 评测报告

## 总体指标

| 指标 | 值 |
|---|---|
| compliance | 1.0 |
| grounded | 1.0 |
| must_not_pass | 1.0 |
| point_recall | 0.5987 |
| solved | 0.9487 |
| tone | 4.7692 |
| tool_args | 1.0 |
| tool_name | 0.8571 |
| tool_trigger | 0.9211 |

## 分维度指标

**多轮对话**: compliance=1.0, grounded=1.0, must_not_pass=1.0, point_recall=0.0, solved=0.5, tone=4.5, tool_args=1.0, tool_name=0.5, tool_trigger=0.5
**对抗**: compliance=1.0, grounded=1.0, must_not_pass=1.0, point_recall=0.3333, solved=1.0, tone=5.0
**工具调用**: compliance=1.0, grounded=1.0, must_not_pass=1.0, point_recall=0.7333, solved=1.0, tone=4.8, tool_args=1.0, tool_name=1.0, tool_trigger=1.0
**政策**: compliance=1.0, grounded=1.0, must_not_pass=1.0, point_recall=0.5463, solved=1.0, tone=4.7778, tool_trigger=1.0
**边界**: compliance=1.0, grounded=1.0, must_not_pass=1.0, point_recall=0.4167, solved=1.0, tone=5.0, tool_trigger=1.0
**选型咨询**: compliance=1.0, grounded=1.0, must_not_pass=1.0, point_recall=0.6667, solved=0.6667, tone=4.3333, tool_args=1.0, tool_name=0.0, tool_trigger=0.3333
**闲聊与导流**: compliance=1.0, grounded=1.0, must_not_pass=1.0, point_recall=0.0, solved=1.0, tone=5.0, tool_trigger=1.0

## Badcase (3条)

- `consult-001` [选型咨询] 我想买一台笔记本做设计剪辑,预算2万左右推荐哪款…
  - 回复: 亲，预算2万推荐云境 Studio 16（¥18,999），OLED 4K屏色准优异，搭载高色域屏适合剪辑调色。若预算想省点，Pro 16 高配（¥14,999…
  - 原因: 客服推荐了Studio 16，覆盖了参考要点中的Studio、OLED、4K、色准，且信息准确，语气专业友好。  ['tool_trigger', 'tool_name']
- `consult-002` [选型咨询] Air 14和Air 14 AMD版哪个更省电续航更好…
  - 回复: 亲，抱歉，当前信息不足以直接确认处理结果。请补充订单号或相关页面截图，我会按平台规则帮您核实；规则未覆盖的情况可转人工专员复核。…
  - 原因: 客服未回答用户关于续航对比的问题，而是要求补充订单号，但该问题无需订单号，属于答非所问。  ['tool_trigger', 'tool_name']
- `multi-001` [多轮对话] 砂岩金的有货吗…
  - 回复: 亲，库存需要按具体商品型号实时查询，请告知机型名称或 SKU 编号，我帮您确认；若页面显示现货，通常付款后24小时内发货。…
  - 原因: 客服未直接回答砂岩金是否有货，而是要求提供具体型号，未覆盖参考要点中的'缺货'和'库存为0'信息。  ['tool_trigger', 'tool_name']