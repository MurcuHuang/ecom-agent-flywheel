# -*- coding: utf-8 -*-
"""快速测试 DeepSeek API 是否可达，再跑完整 baseline 评测。

用法 (在 Windows 命令行/PowerShell 里，cd 到项目根目录):
  python test_api.py
"""
import sys
from src.config import load_project_env

load_project_env()

import os
from openai import OpenAI

base_url = os.getenv("AGENT_BASE_URL")
api_key  = os.getenv("AGENT_API_KEY")
model    = os.getenv("AGENT_MODEL", "deepseek-chat")

print(f"AGENT_BASE_URL : {base_url}")
print(f"AGENT_MODEL    : {model}")
print(f"AGENT_API_KEY  : {api_key[:8]}...{api_key[-4:] if api_key else ''}")
print()

try:
    client = OpenAI(base_url=base_url, api_key=api_key, timeout=15)
    r = client.chat.completions.create(
        model=model,
        messages=[{"role": "user", "content": "你好，回复'连通'两个字即可"}],
        max_tokens=10,
    )
    print("✅  API 可达！回复:", r.choices[0].message.content)
    print()
    print("现在可以运行 baseline 评测：")
    print("  python eval/run_eval.py --evalset eval/evalset_seed.jsonl --tag baseline --skip-judge")
    print()
    print("或带 LLM judge 完整评测：")
    print("  python eval/run_eval.py --evalset eval/evalset_seed.jsonl --tag baseline")
except Exception as e:
    print(f"❌  API 不可达: {e}")
    print()
    print("可能原因：")
    print("  1. 网络/防火墙 block 了 api.deepseek.com")
    print("  2. API Key 无效或额度耗尽")
    print()
    print("验证方法 (在 PowerShell 里)：")
    print(f'  Invoke-WebRequest -Uri "https://api.deepseek.com/v1/models" -Headers @{{Authorization="Bearer {api_key}"}}')
    sys.exit(1)
