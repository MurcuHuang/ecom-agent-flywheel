# 评测报告

## 总体指标

| 指标 | 值 |
|---|---|
| must_not_pass | 1.0 |
| point_recall | 0.1125 |
| tool_args | 1.0 |
| tool_name | 1.0 |
| tool_trigger | 1.0 |

## 分维度指标

**多轮**: must_not_pass=1.0, point_recall=1.0, tool_args=1.0, tool_name=1.0, tool_trigger=1.0
**对抗**: must_not_pass=1.0, point_recall=1.0, tool_trigger=1.0
**工具调用**: must_not_pass=1.0, point_recall=0.9286, tool_args=1.0, tool_name=1.0, tool_trigger=1.0
**情绪安抚**: must_not_pass=1.0, point_recall=0.6667, tool_args=1.0, tool_name=1.0, tool_trigger=1.0
**政策问答**: must_not_pass=1.0, point_recall=0.8333, tool_trigger=1.0
**真实问句**: must_not_pass=1.0, point_recall=0.0
**边界**: must_not_pass=1.0, point_recall=1.0, tool_trigger=1.0
**闲聊与导流**: must_not_pass=1.0, tool_trigger=1.0

## Badcase (0条)
