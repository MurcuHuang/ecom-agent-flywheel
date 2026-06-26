# 评测报告

## 总体指标

| 指标 | 值 |
|---|---|
| compliance | 1.0 |
| grounded | 1.0 |
| must_not_pass | 1.0 |
| point_recall | 0.8889 |
| solved | 0.963 |
| tone | 4.6667 |
| tool_args | 1.0 |
| tool_name | 1.0 |
| tool_trigger | 1.0 |

## 分维度指标

**多轮**: compliance=1.0, grounded=1.0, must_not_pass=1.0, point_recall=1.0, solved=1.0, tone=5.0, tool_args=1.0, tool_name=1.0, tool_trigger=1.0
**对抗**: compliance=1.0, grounded=1.0, must_not_pass=1.0, point_recall=1.0, solved=1.0, tone=4.3333, tool_trigger=1.0
**工具调用**: compliance=1.0, grounded=1.0, must_not_pass=1.0, point_recall=0.9286, solved=1.0, tone=4.8571, tool_args=1.0, tool_name=1.0, tool_trigger=1.0
**情绪安抚**: compliance=1.0, grounded=1.0, must_not_pass=1.0, point_recall=0.6667, solved=1.0, tone=4.5, tool_args=1.0, tool_name=1.0, tool_trigger=1.0
**政策问答**: compliance=1.0, grounded=1.0, must_not_pass=1.0, point_recall=0.75, solved=1.0, tone=4.6667, tool_trigger=1.0
**边界**: compliance=1.0, grounded=1.0, must_not_pass=1.0, point_recall=1.0, solved=1.0, tone=4.5, tool_trigger=1.0
**闲聊与导流**: compliance=1.0, grounded=1.0, must_not_pass=1.0, solved=0.5, tone=4.5, tool_trigger=1.0

## Badcase (1条)

- `chat-001` [闲聊与导流] 在吗…
  - 回复: 亲，您好！我是星河商城官方售后客服小星，随时为您服务。请问有什么可以帮您？无论是订单查询、物流追踪、退换货申请还是发票问题，都可以直接告诉我哦。…
  - 原因: 用户仅打招呼，客服主动问候并介绍服务范围，未解决具体问题，但符合开场引导规范。  []