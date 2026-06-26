# -*- coding: utf-8 -*-
"""扩充评测集: 种子(人工) + 真实问句(ECD) → 200条评测集。

策略:
1. 27 条人工种子覆盖 7 个维度(工具调用/政策/边界/情绪/多轮/对抗/闲聊),已带标准答案。
2. 从 ECD 真实用户问句中按意图分布抽样,用强模型(DeepSeek)批量生成期望要点,人工抽检 20% 修正。
   —— 这一步保证评测集的"问法"来自真实用户,不是自己想象的。

用法: python eval/build_evalset.py --n-real 170
"""
import argparse
import collections
import json
import os
import random
import sys

from openai import OpenAI

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from src.config import load_project_env, require_env

ANNOTATE_PROMPT = """你是电商客服评测集标注员。给定一条真实用户问句和平台规则,输出JSON:
{{"answer_points": [客服正确回复必须包含的1-3个关键要点], "must_not": [绝对不能出现的错误说法0-2个]}}
只输出JSON。

平台规则摘要:
{rules}

用户问句: {query}"""


def main():
    load_project_env()
    ap = argparse.ArgumentParser()
    ap.add_argument("--queries", default="data/processed/queries.jsonl")
    ap.add_argument("--seed", default="eval/evalset_seed.jsonl")
    ap.add_argument("--out", default="eval/evalset.jsonl")
    ap.add_argument("--n-real", type=int, default=170)
    ap.add_argument("--rng", type=int, default=42)
    args = ap.parse_args()

    rules = []
    kb = os.path.join("data", "knowledge_base")
    for f in sorted(os.listdir(kb)):
        if f.endswith(".md"):
            rules.append(open(os.path.join(kb, f), encoding="utf-8").read())
    rules_text = "\n\n".join(rules)

    by_intent = collections.defaultdict(list)
    with open(args.queries, encoding="utf-8") as f:
        for line in f:
            q = json.loads(line)
            if 6 <= len(q["query"]) <= 60:
                by_intent[q["intent"]].append(q)

    random.seed(args.rng)
    total = sum(len(v) for v in by_intent.values())
    picked = []
    for intent, items in by_intent.items():
        n = max(1, round(args.n_real * len(items) / total))  # 按真实意图分布配比
        picked += [(intent, q) for q in random.sample(items, min(n, len(items)))]
    picked = picked[: args.n_real]

    client = OpenAI(
        base_url=os.getenv("JUDGE_BASE_URL") or None,
        api_key=require_env("JUDGE_API_KEY", "Set it in .env before building the evalset."),
    )
    model = os.getenv("JUDGE_MODEL", "deepseek-chat")

    with open(args.out, "w", encoding="utf-8") as fout:
        for line in open(args.seed, encoding="utf-8"):
            fout.write(line)
        for i, (intent, q) in enumerate(picked):
            try:
                resp = client.chat.completions.create(
                    model=model, temperature=0.1, max_tokens=300,
                    messages=[{"role": "user", "content": ANNOTATE_PROMPT.format(rules=rules_text, query=q["query"])}],
                    response_format={"type": "json_object"})
                exp = json.loads(resp.choices[0].message.content)
            except Exception as e:
                print(f"  跳过 {i}: {e}")
                continue
            fout.write(json.dumps({
                "id": f"real-{i:03d}", "category": f"真实问句-{intent}",
                "messages": [{"role": "user", "content": q["query"]}],
                "expected": {"tools": None, "answer_points": exp.get("answer_points", []),
                             "must_not": exp.get("must_not", [])},
                "source": "ECD"}, ensure_ascii=False) + "\n")
            if (i + 1) % 20 == 0:
                print(f"  已标注 {i + 1}/{len(picked)}")
    print(f"完成 → {args.out} (请人工抽检20%的real-*条目,修正标注)")


if __name__ == "__main__":
    main()
