#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""校验 sft_round1.json（贴合 synthesize.py 设计意图），输出清洗后数据 + 报告。
检查项：
  1) 格式完整性：角色顺序、function_call/observation 配对与 JSON 可解析、空轮。
  2) 跨品类串货：硬约束「只卖云境笔记本」。干扰品出现在 observation 但 gpt 正确导流 → 保留；
     gpt 把干扰品当正常商品受理 → 剔除（污染）。
  3) 样本内自相矛盾：observation 库存=0 但 gpt 说有货。
注：合成的虚构订单号/SKU 属正常（教师被允许造自洽新单），不与 orders.json 做精确比对。"""
import json, re
from collections import Counter

import argparse, os
_ap=argparse.ArgumentParser()
_ap.add_argument("--in", dest="inp", default="flywheel/sft_round1.json")
_ap.add_argument("--out", default=None, help="清洗后输出, 默认 <in>_clean.json")
_A=_ap.parse_args()
IN=_A.inp
OUT_CLEAN=_A.out or IN.replace(".json","_clean.json")
OUT_REJECT=IN.replace(".json","_rejected.jsonl")
data=json.load(open(IN,encoding="utf-8"))

OFFBRAND=["羽绒服","空气炸锅","炸锅","降噪耳机","耳机","钢笔","自行车","四件套","床品","电动牙刷","牙刷","羽绒"]
REDIRECT=re.compile(r"只(卖|销售)|仅(销售|售卖|经营)|不(卖|销售|经营)|不属于本店|不在.{0,6}销售范围|下错|专卖店|本店(仅|只)|不是本店|非本店")
def jparse(s):
    try: return json.loads(s)
    except: return None

format_errs=Counter(); reject={}
def rej(i,r): reject.setdefault(i,[]).append(r)

for i,ex in enumerate(data):
    conv=ex.get("conversations",[])
    if not conv: rej(i,"empty_conv"); format_errs["empty_conv"]+=1; continue
    roles=[m.get("from") for m in conv]
    if roles[0]!="human": format_errs["not_start_human"]+=1
    if roles[-1]!="gpt": format_errs["not_end_gpt"]+=1
    for j,m in enumerate(conv):
        fr=m.get("from")
        if fr=="function_call":
            if j+1>=len(conv) or conv[j+1].get("from")!="observation": rej(i,"fc_without_obs")
            if jparse(m.get("value","")) is None: rej(i,"fc_unparsable")
        if fr=="observation" and (j==0 or conv[j-1].get("from")!="function_call"): rej(i,"obs_without_fc")
        if not str(m.get("value","")).strip(): rej(i,"empty_turn")

    text=" ".join(str(m.get("value","")) for m in conv)
    gpt_text=" ".join(m["value"] for m in conv if m.get("from")=="gpt")
    hit=next((k for k in OFFBRAND if k in text),None)
    if hit and not REDIRECT.search(gpt_text):
        rej(i,f"offbrand_contamination:{hit}")

    for j,m in enumerate(conv):
        if m.get("from")!="observation": continue
        obs=jparse(m.get("value",""))
        if not isinstance(obs,dict): continue
        stock=obs.get("stock", obs.get("inventory"))
        nxt=next((c["value"] for c in conv[j+1:] if c.get("from")=="gpt"),"")
        if stock==0 and re.search(r"有货|有现货|现货充足|可下单|尽快为您发货",nxt) and not re.search(r"无货|缺货|售罄|暂时没有",nxt):
            rej(i,"contradiction:stock0_but_instock")

clean=[ex for i,ex in enumerate(data) if i not in reject]
cat=Counter(r.split(':')[0] for rs in reject.values() for r in rs)
print("="*60)
print(f"总样本: {len(data)}")
print(f"格式问题: {dict(format_errs) or '无'}")
print(f"剔除分类: {dict(cat)}")
print(f"剔除: {len(reject)}  ->  保留: {len(clean)}")
print("="*60)
json.dump(clean,open(OUT_CLEAN,"w",encoding="utf-8"),ensure_ascii=False,indent=1)
with open(OUT_REJECT,"w",encoding="utf-8") as f:
    for i in sorted(reject):
        f.write(json.dumps({"idx":i,"reasons":reject[i],"sample":data[i]},ensure_ascii=False)+"\n")
print(f"已写 clean: {OUT_CLEAN} ({len(clean)} 条)")
print(f"已写 rejected: {OUT_REJECT} ({len(reject)} 条)")
