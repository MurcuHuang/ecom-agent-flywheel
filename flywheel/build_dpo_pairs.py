# -*- coding: utf-8 -*-
"""可选加分项·奖励机制: 从评测badcase构造DPO偏好对。

思路 (对应JD"强化学习与奖励机制设计"):
- chosen  = 教师模型在该badcase上的标准回复(带规则与工具结果重新生成)
- rejected = 被测模型的失败回复
- 隐式奖励信号 = 双层评测体系的判定 (must_not违规 / solved=0 / grounded=0)
即:评测体系本身就是Reward来源,这是"评测-训练联动"的关键叙事。

用法: python flywheel/build_dpo_pairs.py --records reports/after-sft/records.jsonl --out flywheel/dpo_pairs.json
"""
import argparse
import json
import os
import sys

from openai import OpenAI

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from src.config import load_project_env, require_env

FIX_PROMPT = """你是金牌电商客服。依据平台规则和工具返回数据,重写一条标准回复(150字内,具体、不编造、有共情)。

平台规则:
{rules}

对话:
{history}

工具调用结果: {tools}

之前的失败回复(供参考,不要犯同样错误): {bad_reply}
失败原因: {reason}

直接输出标准回复文本。"""


def main():
    load_project_env()
    ap = argparse.ArgumentParser()
    ap.add_argument("--records", required=True)
    ap.add_argument("--out", default="flywheel/dpo_pairs.json")
    args = ap.parse_args()

    rules = "\n\n".join(open(os.path.join("data", "knowledge_base", f), encoding="utf-8").read()
                        for f in sorted(os.listdir("data/knowledge_base")) if f.endswith(".md"))
    client = OpenAI(
        base_url=os.getenv("JUDGE_BASE_URL") or None,
        api_key=require_env("JUDGE_API_KEY", "Set it in .env before building DPO pairs."),
    )
    model = os.getenv("JUDGE_MODEL", "deepseek-chat")

    pairs = []
    for line in open(args.records, encoding="utf-8"):
        r = json.loads(line)
        bad = (r.get("rule", {}).get("must_not_pass") == 0
               or r.get("judge", {}).get("solved") == 0
               or r.get("judge", {}).get("grounded") == 0)
        if not bad:
            continue
        history = "\n".join(f"{m['role']}: {m['content']}" for m in r["messages"])
        reason = r.get("judge", {}).get("reason", "") + str(r.get("rule", {}).get("violations", ""))
        try:
            resp = client.chat.completions.create(model=model, temperature=0.3, max_tokens=400,
                messages=[{"role": "user", "content": FIX_PROMPT.format(
                    rules=rules, history=history,
                    tools=json.dumps(r["pred"].get("tool_trace", []), ensure_ascii=False),
                    bad_reply=r["pred"]["reply"], reason=reason)}])
            chosen = resp.choices[0].message.content.strip()
        except Exception as e:
            print("skip:", e)
            continue
        pairs.append({
            "conversations": [{"from": "human", "value": m["content"]} if m["role"] == "user"
                              else {"from": "gpt", "value": m["content"]} for m in r["messages"]],
            "chosen": {"from": "gpt", "value": chosen},
            "rejected": {"from": "gpt", "value": r["pred"]["reply"]},
        })

    with open(args.out, "w", encoding="utf-8") as f:
        json.dump(pairs, f, ensure_ascii=False, indent=1)
    print(f"{len(pairs)} 个偏好对 → {args.out}")


if __name__ == "__main__":
    main()
