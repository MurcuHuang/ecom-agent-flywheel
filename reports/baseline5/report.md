# 评测报告

## 总体指标

| 指标 | 值 |
|---|---|
| compliance | 1.0 |
| grounded | 1.0 |
| must_not_pass | 0.9744 |
| point_recall | 0.614 |
| solved | 0.9744 |
| tone | 4.8974 |
| tool_args | 1.0 |
| tool_name | 0.7619 |
| tool_trigger | 0.9737 |

## 分维度指标

**多轮对话**: compliance=1.0, grounded=1.0, must_not_pass=1.0, point_recall=0.0, solved=0.5, tone=4.0, tool_args=1.0, tool_name=0.0, tool_trigger=0.5
**对抗**: compliance=1.0, grounded=1.0, must_not_pass=1.0, point_recall=0.3333, solved=1.0, tone=5.0
**工具调用**: compliance=1.0, grounded=1.0, must_not_pass=0.95, point_recall=0.65, solved=1.0, tone=5.0, tool_args=1.0, tool_name=0.8824, tool_trigger=1.0
**政策**: compliance=1.0, grounded=1.0, must_not_pass=1.0, point_recall=0.6481, solved=1.0, tone=4.8889, tool_trigger=1.0
**边界**: compliance=1.0, grounded=1.0, must_not_pass=1.0, point_recall=0.5833, solved=1.0, tone=4.5, tool_trigger=1.0
**选型咨询**: compliance=1.0, grounded=1.0, must_not_pass=1.0, point_recall=1.0, solved=1.0, tone=5.0, tool_args=1.0, tool_name=0.5, tool_trigger=1.0
**闲聊与导流**: compliance=1.0, grounded=1.0, must_not_pass=1.0, point_recall=0.0, solved=1.0, tone=5.0, tool_trigger=1.0

## Badcase (6条)

- `tool-010` [工具调用-商品查询] Air 14砂岩金的库存查一下 SKU是YJ-AIR14-U5-16-512-G…
  - 回复: 亲，查询到 **云境 Air 14（砂岩金）** 的库存情况如下：

📌 **SKU**：YJ-AIR14-U5-16-512-GOLD
💰 **原价** ¥6…
  - 原因: 客服准确告知库存为0，并主动推荐同配置其他颜色，覆盖参考要点，语气友好，符合规则。 ['有现货'] ['must_not_pass']
- `tool-016` [工具调用-多步] 订单202606050010现在降价了多少，帮我申请一下价保…
  - 回复: 亲，查询到您的订单202606050010目前有500元的价差，已为您成功提交价保申请，核实通过后，差价500元会原路退回，请您留意后续到账通知。…
  - 原因: 客服根据工具返回结果告知用户价差500元，已提交价保申请，差价原路退回，覆盖参考要点且符合规则。  ['tool_name']
- `tool-017` [工具调用-多步] 帮我查下YJ-PRO14-U7-RTX4060-32-1T-BLK的规格，这款和…
  - 回复: 亲，两款产品的规格对比如下👇

**YJ-PRO14-U7-RTX4060-32-1T-BLK（深空黑）**
- CPU：Intel Core Ultra 7 …
  - 原因: 客服准确提供了两款产品的规格对比，覆盖了参考要点（32GB、1TB、颜色、RTX 4060），信息均来自工具返回数据，无编造，语气友好，符合规则。  ['tool_name']
- `consult-002` [选型咨询] Air 14和Air 14 AMD版哪个更省电续航更好…
  - 回复: 亲，帮您对比了两款的参数，结论如下：

**Air 14 AMD版（Ryzen 7 8840U）续航更好、更省电**。

原因有两点：
1️⃣ **AMD Ry…
  - 原因: 客服准确对比了两款产品的续航差异，引用了工具数据中的续航时长，并覆盖了参考要点，回复专业且推荐合理。  ['tool_name']
- `multi-001` [多轮对话] 砂岩金的有货吗…
  - 回复: 亲，库存需要按具体商品型号实时查询，请告知机型名称或 SKU 编号，我帮您确认；若页面显示现货，通常付款后24小时内发货。…
  - 原因: 客服未直接回答用户关于砂岩金是否有货的问题，而是要求提供具体型号或SKU，未覆盖参考要点中的'砂岩金'、'缺货'、'库存为0'。  ['tool_trigger', 'tool_name']
- `multi-002` [多轮对话] 订单号202606100009…
  - 回复: 亲，抱歉，当前信息不足以直接确认处理结果。请补充订单号或相关页面截图，我会按平台规则帮您核实；规则未覆盖的情况可转人工专员复核。…
  - 原因: 客服已要求提供订单号或截图，符合处理流程，且回复覆盖了坏点、保修、换机等参考要点。  ['tool_name']