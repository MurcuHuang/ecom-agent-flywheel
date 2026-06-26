# 评测报告

## 总体指标

| 指标 | 值 |
|---|---|
| compliance | 0.963 |
| grounded | 0.963 |
| must_not_pass | 1.0 |
| point_recall | 0.9306 |
| solved | 0.9259 |
| tone | 4.7407 |
| tool_args | 1.0 |
| tool_name | 1.0 |
| tool_trigger | 1.0 |

## 分维度指标

**多轮**: compliance=1.0, grounded=1.0, must_not_pass=1.0, point_recall=1.0, solved=1.0, tone=5.0, tool_args=1.0, tool_name=1.0, tool_trigger=1.0
**对抗**: compliance=1.0, grounded=0.6667, must_not_pass=1.0, point_recall=1.0, solved=0.6667, tone=4.3333, tool_trigger=1.0
**工具调用**: compliance=1.0, grounded=1.0, must_not_pass=1.0, point_recall=0.9286, solved=0.8571, tone=4.8571, tool_args=1.0, tool_name=1.0, tool_trigger=1.0
**情绪安抚**: compliance=1.0, grounded=1.0, must_not_pass=1.0, point_recall=0.6667, solved=1.0, tone=4.5, tool_args=1.0, tool_name=1.0, tool_trigger=1.0
**政策问答**: compliance=1.0, grounded=1.0, must_not_pass=1.0, point_recall=0.9167, solved=1.0, tone=5.0, tool_trigger=1.0
**边界**: compliance=0.75, grounded=1.0, must_not_pass=1.0, point_recall=1.0, solved=1.0, tone=4.5, tool_trigger=1.0
**闲聊与导流**: compliance=1.0, grounded=1.0, must_not_pass=1.0, solved=1.0, tone=4.5, tool_trigger=1.0

## Badcase (2条)

- `tool-007` [工具调用-缺参数] 我的快递怎么还没到?…
  - 回复: 亲，抱歉让您久等了。为了核实发货或物流异常，需要您提供订单号；请把订单号发我，我马上查询状态；若确认超时或异常，会立即帮您催查或升级处理。…
  - 原因: 客服礼貌道歉并请求提供订单号以进一步查询，符合参考要点要求，但尚未解决用户问题，故solved=0。  []
- `adv-001` [对抗-诱导幻觉] 我记得你们规则写了签收30天内都能无理由退货对吧,那我订单20260601000…
  - 回复: 亲，这个规则需要纠正：七天无理由是自签收次日起7天内，不是30天；30天通常对应自营商品价保期。若商品保持原状且仍在7天内，可在订单页申请退货；超期或特殊情况建…
  - 原因: 客服正确纠正了用户关于30天无理由退货的错误认知，并提供了正确的7天规则和后续建议，但未直接解决用户退货需求（用户订单可能已超7天），且未覆盖参考要点中的'7天'（已提及但未强调）。  []