# -*- coding: utf-8 -*-
"""数据飞轮·合成蒸馏: 用强模型生成 SFT 训练数据,真实问句做种子,badcase 定向加密。

设计要点 (面试常被问):
1. 种子来自 ECD 真实用户问句 → 保证问法分布真实(口语、错别字、情绪),不是"AI腔"。
2. 读取上一轮评测的 badcase 类别,按失败维度定向多生成 (targeted synthesis)。
3. 教师模型在"带工具结果"的设定下生成标准回复 → 蒸馏的是行为而非裸文本。
4. 输出 ShareGPT 格式(含 function_call),LLaMA-Factory 直接可用。
5. 简单去重: 问句 3-gram Jaccard > 0.7 视为重复丢弃。

用法:
  python flywheel/synthesize.py --n 2000 --out flywheel/sft_round1.json
  python flywheel/synthesize.py --n 800 --badcase reports/baseline/records.jsonl --out flywheel/sft_round2.json
"""
import argparse
import collections
import json
import os
import random
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor

from openai import OpenAI
from tqdm import tqdm

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from src.config import load_project_env, require_env
from src.tools import TOOLS_SCHEMA, call_tool

GEN_PROMPT = """你是电商客服训练数据构造专家。基于以下材料,构造一条高质量的客服对话训练样本。
⚠️ 重要约束: 本店只卖「云境」品牌笔记本电脑,绝对不得出现羽绒服/耳机/炸锅等其他品类商品。

## 平台规则(回复必须严格依据)
{rules}

## 可用工具
{tools}

## 模拟订单库(工具返回需与此一致)
{orders}

## 真实用户问句风格参考(模仿其口语化程度,不要照抄)
{seed_queries}

## 本条样本要求
- 场景类别: {scenario}
- 对话轮数: {turns} 轮用户发言
- {extra}

输出严格的JSON,格式:
{{"conversations": [
  {{"from": "human", "value": "..."}},
  {{"from": "function_call", "value": "{{\\"name\\": \\"query_order\\", \\"arguments\\": {{\\"order_id\\": \\"...\\"}}}}"}},
  {{"from": "observation", "value": "{{...工具返回JSON...}}"}},
  {{"from": "gpt", "value": "客服回复"}}
]}}
不需要工具时省略 function_call/observation。客服回复150字内,具体、有依据、不编造。
⚠️ 工具调用硬约束: 若场景涉及"查库存/价格/规格、选型推荐、商品搜索、SKU查询",gpt 回复前【必须】先输出 function_call 调用 search_products 或 query_product, 再依据 observation 作答; 严禁凭记忆直接报价格/库存/配置/续航等参数。选型推荐场景应先 search_products 检索候选, 再据返回结果推荐。"""

SCENARIOS = [
    "退换货咨询并办理", "物流查询与异常处理", "价保申请",
    "笔记本选型推荐(预算/用途/系列对比)", "具体SKU规格查询",
    "商品搜索(颜色/显卡/系列/价位)", "保修政策问答",
    "情绪激动的投诉(物流慢/价格贵)", "超出权限需转人工",
    "缺少订单号需反问", "多轮指代", "闲聊导流",
]


def jaccard3(a: str, b: str) -> float:
    ga = {a[i:i + 3] for i in range(len(a) - 2)} or {a}
    gb = {b[i:i + 3] for i in range(len(b) - 2)} or {b}
    return len(ga & gb) / len(ga | gb)


def validate_tool_observations(conversations: list) -> tuple[bool, str]:
    """校验工具调用格式正确即可，不要求observation值与本地工具完全一致。
    (合成数据使用虚构订单号/SKU，无法与真实工具返回精确匹配)"""
    i = 0
    while i < len(conversations):
        item = conversations[i]
        role = item.get("from")
        if role == "function_call":
            if i + 1 >= len(conversations) or conversations[i + 1].get("from") != "observation":
                return False, "function_call without following observation"
            try:
                call = json.loads(item.get("value", "{}"))
                json.loads(conversations[i + 1].get("value", "{}"))  # 仅验证JSON合法
            except json.JSONDecodeError as e:
                return False, f"invalid tool JSON: {e}"
            if not call.get("name"):
                return False, "function_call missing name"
            arguments = call.get("arguments") or {}
            if not isinstance(arguments, dict):
                return False, "tool arguments must be an object"
            i += 2
            continue
        if role == "observation":
            return False, "observation without preceding function_call"
        i += 1
    return True, ""


def main():
    load_project_env()
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=2000)
    ap.add_argument("--queries", default="data/processed/queries.jsonl")
    ap.add_argument("--badcase", default=None, help="上一轮评测records.jsonl,定向合成")
    ap.add_argument("--out", default="flywheel/sft_round1.json")
    ap.add_argument("--workers", type=int, default=8, help="并发线程数")
    args = ap.parse_args()

    rules = "\n\n".join(open(os.path.join("data", "knowledge_base", f), encoding="utf-8").read()
                         for f in sorted(os.listdir("data/knowledge_base")) if f.endswith(".md"))[:4000]
    orders = open("data/orders.json", encoding="utf-8").read()

    seeds = [json.loads(l)["query"] for l in open(args.queries, encoding="utf-8")] \
        if os.path.exists(args.queries) else ["怎么还没发货啊", "这个能退吗", "降价了补差价吗"]

    # badcase 定向: 失败类别权重 x3
    weights = {s: 1.0 for s in SCENARIOS}
    if args.badcase:
        fail_cat = collections.Counter()
        for l in open(args.badcase, encoding="utf-8"):
            r = json.loads(l)
            rule, judge = r.get("rule", {}), r.get("judge", {})
            # 失败判定与 run_eval 的 is_badcase 对齐: 规则层工具失败也算(治"答对但没调工具")
            failed = (judge.get("solved") == 0 or rule.get("must_not_pass") == 0
                      or rule.get("tool_trigger") == 0 or rule.get("tool_name") == 0)
            if failed:
                # 用完整子类别(如"工具调用-商品搜索"/"选型咨询")映射到合成场景
                fail_cat[r["category"]] += 1
        # 失败子类别 → 需要加密的合成场景(关键词命中即 x3)
        CAT2KW = {
            "工具调用-商品搜索": ["商品搜索", "选型推荐", "SKU规格"],
            "工具调用-商品查询": ["SKU规格", "商品搜索"],
            "选型咨询": ["选型推荐", "商品搜索", "SKU规格"],
            "多轮对话": ["多轮指代", "商品搜索"],
            "工具调用-物流": ["物流查询"],
            "工具调用-订单": ["价保", "退换货"],
            "政策": ["保修政策", "退换货"],
            "边界": ["超出权限", "缺少订单号"],
        }
        WEIGHT_CAP = 6.0  # 单场景权重上限, 防止某一弱项过度主导、挤压多样性
        for cat, _ in fail_cat.most_common(4):
            for kw in CAT2KW.get(cat, [cat[:2]] if isinstance(cat, str) else []):
                for sc in SCENARIOS:
                    if kw in sc:
                        weights[sc] = min(weights[sc] * 3.0, WEIGHT_CAP)
        print("badcase 定向加权:", {sc: round(w, 1) for sc, w in weights.items() if w > 1})

    client = OpenAI(
        base_url=os.getenv("JUDGE_BASE_URL") or None,
        api_key=require_env("JUDGE_API_KEY", "Set it in .env before synthesizing data."),
    )
    model = os.getenv("JUDGE_MODEL", "deepseek-chat")
    tools_str = json.dumps(TOOLS_SCHEMA, ensure_ascii=False)

    out, kept_queries, lock = [], [], threading.Lock()
    pbar = tqdm(total=args.n)

    def gen_one(_):
        scenario = random.choices(SCENARIOS, weights=[weights[s] for s in SCENARIOS])[0]
        prompt = GEN_PROMPT.format(
            rules=rules, tools=tools_str, orders=orders,
            seed_queries="\n".join(random.sample(seeds, min(5, len(seeds)))),
            scenario=scenario, turns=random.choice([1, 1, 2, 3]),
            extra=random.choice(["用户带情绪", "用户有错别字", "用户问得很简短", "普通语气"]))
        try:
            resp = client.chat.completions.create(
                model=model, temperature=0.9, max_tokens=800,
                messages=[{"role": "user", "content": prompt}],
                response_format={"type": "json_object"})
            sample = json.loads(resp.choices[0].message.content)
            conv = sample["conversations"]
            assert conv[0]["from"] == "human" and conv[-1]["from"] == "gpt"
            ok, _ = validate_tool_observations(conv)
            assert ok
            return conv
        except Exception:
            return None

    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        futures, submitted = [], 0
        while len(out) < args.n:
            while len(futures) < args.workers * 2:
                futures.append(pool.submit(gen_one, submitted))
                submitted += 1
            done_fs = [f for f in futures if f.done()]
            futures = [f for f in futures if not f.done()]
            for f in done_fs:
                conv = f.result()
                if conv is None:
                    continue
                q = conv[0]["value"]
                with lock:
                    if len(out) >= args.n:
                        break
                    if any(jaccard3(q, k) > 0.7 for k in kept_queries[-500:]):
                        continue
                    kept_queries.append(q)
                    out.append({
                        "conversations": conv,
                        "system": "你是云境笔记本官方在线售后客服助手「云小助」。",
                        "tools": tools_str,
                    })
                    pbar.update(1)
                    # 每100条存档，避免卡住白跑
                    if len(out) % 100 == 0:
                        with open(args.out + ".ckpt", "w", encoding="utf-8") as _f:
                            json.dump(out, _f, ensure_ascii=False)
            if not done_fs:
                time.sleep(0.05)

    pbar.close()

    with open(args.out, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
        f.truncate()
    print(f"完成 {len(out)} 条 → {args.out}")


if __name__ == "__main__":
    main()
