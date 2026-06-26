# -*- coding: utf-8 -*-
"""探针：直接打本地 vLLM，看模型对'需要调工具'的问题到底吐什么。
   判定 tool-call 是否被正确解析成结构化 tool_calls，还是漏成了纯文本。
   用法: AGENT_MODEL=/home/yuhao/LLaMA-Factory/models/qwen3.5-9b-ecom-cs python eval/probe_vllm.py
"""
import json, os
from openai import OpenAI

client = OpenAI(base_url=os.getenv("AGENT_BASE_URL","http://localhost:8000/v1"),
                api_key=os.getenv("AGENT_API_KEY","dummy"))
model = os.getenv("AGENT_MODEL")  # 必须与 served_model_name 一致
TOOLS = [{"type":"function","function":{
    "name":"query_product",
    "description":"按 SKU 查询商品规格、价格、库存",
    "parameters":{"type":"object","properties":{"sku":{"type":"string"}},"required":["sku"]}}}]

resp = client.chat.completions.create(
    model=model, temperature=0.0, max_tokens=400, tools=TOOLS, tool_choice="auto",
    messages=[
        {"role":"system","content":"你是云境笔记本客服。查规格/库存必须调用 query_product，不要凭记忆回答。"},
        {"role":"user","content":"YJ-STUDIO16-U9-RTX4080-32-2T-GRAY这款多少钱保修多久"},
    ])
m = resp.choices[0].message
print("="*60)
print("finish_reason:", resp.choices[0].finish_reason)
print("--- message.content（正文）---")
print(repr(m.content))
print("--- message.tool_calls（结构化解析）---")
if m.tool_calls:
    for tc in m.tool_calls:
        print("  PARSED OK ->", tc.function.name, tc.function.arguments)
else:
    print("  None  ← 没解析出 tool_calls")
print("="*60)
# 诊断
if m.tool_calls:
    print("结论：tool-call 被正确解析。问题可能在 agent.py 清洗或别处。")
elif m.content and ("<tool_call>" in m.content or '"name"' in m.content or "query_product" in m.content):
    print("结论：模型确实想调工具，但被当成纯文本——解析器不匹配。换 --tool-call-parser。")
else:
    print("结论：模型没调工具、直接答（过拟合背诵）。需从数据/训练侧治理。")
