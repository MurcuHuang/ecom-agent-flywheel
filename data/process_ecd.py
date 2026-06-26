# -*- coding: utf-8 -*-
"""清洗 ECD 真实淘宝客服语料,产出三类资产:

1. dialogues.jsonl   重建的真实多轮对话 (label=1 的正样本, 奇偶轮交替还原 user/assistant)
2. queries.jsonl     去重后的真实用户问句 → 评测集与合成数据的种子
3. stats.md          数据统计报告 (轮数分布 / 问句长度 / 意图粗分类)

用法: python data/process_ecd.py --max-sessions 200000
"""
import argparse
import collections
import hashlib
import json
import os
import re

# 基于关键词的意图粗分类 —— 用于分析真实问题分布,指导评测集配比
INTENT_RULES = [
    ("退换货", ["退货", "退款", "换货", "退了", "七天", "无理由", "退回"]),
    ("物流", ["发货", "物流", "快递", "到哪", "几天到", "单号", "签收", "揽收", "派送"]),
    ("价格优惠", ["便宜", "优惠", "降价", "价保", "差价", "券", "满减", "打折", "活动"]),
    ("商品咨询", ["尺码", "颜色", "材质", "多大", "适合", "有货", "库存", "什么时候补"]),
    ("发票保修", ["发票", "保修", "维修", "质保", "三包"]),
    ("催办投诉", ["催", "投诉", "怎么还没", "太慢", "差评", "举报"]),
]


def classify_intent(text: str) -> str:
    for intent, kws in INTENT_RULES:
        if any(k in text for k in kws):
            return intent
    return "其他"


def resolve_input(path: str) -> str:
    if os.path.exists(path):
        return path
    candidates = [
        os.path.join("data", "raw", "E-commerce dataset", "train.txt"),
        os.path.join(os.path.dirname(__file__), "raw", "E-commerce dataset", "train.txt"),
    ]
    for cand in candidates:
        if os.path.exists(cand):
            return cand
    raise FileNotFoundError(f"找不到 ECD 训练文件: {path}")


def clean(text: str) -> str:
    text = re.sub(r"\[数字x\]|\[金额x\]|\[站点x\]|\[姓名x\]|\[电话x\]|\[地址x\]|\[链接x\]|\[商品快照\]", "", text)
    text = re.sub(r"\s+", " ", text).strip()
    text = re.sub(r"(?<=[\u4e00-\u9fff0-9])\s+(?=[\u4e00-\u9fff0-9A-Za-z])", "", text)
    text = re.sub(r"(?<=[A-Za-z])\s+(?=[\u4e00-\u9fff0-9])", "", text)
    text = re.sub(r"\s+([，。！？、；：,.!?])", r"\1", text)
    text = re.sub(r"([，。！？、；：,.!?])\s+", r"\1", text)
    return text.strip()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", default="data/raw/train.txt")
    ap.add_argument("--outdir", default="data/processed")
    ap.add_argument("--max-sessions", type=int, default=200000)
    ap.add_argument("--min-query-len", type=int, default=4)
    args = ap.parse_args()

    args.input = resolve_input(args.input)
    os.makedirs(args.outdir, exist_ok=True)
    n_dialogue, seen_query = 0, set()
    intent_counter, turn_counter = collections.Counter(), collections.Counter()

    f_dia = open(os.path.join(args.outdir, "dialogues.jsonl"), "w", encoding="utf-8")
    f_qry = open(os.path.join(args.outdir, "queries.jsonl"), "w", encoding="utf-8")

    with open(args.input, encoding="utf-8") as f:
        for line in f:
            parts = [clean(p) for p in line.rstrip("\n").split("\t")]
            if len(parts) < 3 or parts[0] != "1":  # 只取正样本(真实成对的上下文+回复)
                continue
            utterances, response = [p for p in parts[1:-1] if p], parts[-1]
            if not utterances or not response:
                continue

            # ECD 会话以用户发起、客服结尾,按奇偶还原角色
            messages = []
            for i, u in enumerate(utterances):
                messages.append({"role": "user" if i % 2 == 0 else "assistant", "content": u})
            messages.append({"role": "assistant", "content": response})

            f_dia.write(json.dumps({"messages": messages}, ensure_ascii=False) + "\n")
            turn_counter[len(messages)] += 1
            n_dialogue += 1

            # 抽真实用户问句作种子
            for m in messages:
                if m["role"] != "user" or len(m["content"]) < args.min_query_len:
                    continue
                h = hashlib.md5(m["content"].encode()).hexdigest()
                if h in seen_query:
                    continue
                seen_query.add(h)
                intent = classify_intent(m["content"])
                intent_counter[intent] += 1
                f_qry.write(json.dumps({"query": m["content"], "intent": intent}, ensure_ascii=False) + "\n")

            if n_dialogue >= args.max_sessions:
                break

    f_dia.close()
    f_qry.close()

    total_q = sum(intent_counter.values())
    with open(os.path.join(args.outdir, "stats.md"), "w", encoding="utf-8") as f:
        f.write("# ECD 真实语料统计\n\n")
        f.write(f"- 重建对话数: {n_dialogue}\n- 去重用户问句数: {total_q}\n\n")
        f.write("## 意图分布 (评测集应按此配比)\n\n| 意图 | 数量 | 占比 |\n|---|---|---|\n")
        for intent, c in intent_counter.most_common():
            f.write(f"| {intent} | {c} | {c / total_q:.1%} |\n")
        f.write("\n## 轮数分布\n\n| 总消息数 | 会话数 |\n|---|---|\n")
        for t, c in sorted(turn_counter.items()):
            f.write(f"| {t} | {c} |\n")
    print(f"完成: {n_dialogue} 个对话, {total_q} 条去重问句 → {args.outdir}/")


if __name__ == "__main__":
    main()
