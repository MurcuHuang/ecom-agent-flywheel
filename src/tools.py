# -*- coding: utf-8 -*-
"""模拟业务工具层: 订单查询 / 物流查询 / 退款工单 / 价保申请 / 商品查询。

真实业务中这里是内部 API;本项目用本地 orders.json / catalog.json 模拟,
重点在于让模型学会"什么时候调用哪个工具、参数是否正确"。
"""
import json
import os

_ORDERS = None
_CATALOG = None


def _orders():
    global _ORDERS
    if _ORDERS is None:
        path = os.path.join(os.path.dirname(__file__), "..", "data", "orders.json")
        with open(path, encoding="utf-8") as f:
            _ORDERS = json.load(f)
    return _ORDERS


def _catalog():
    global _CATALOG
    if _CATALOG is None:
        path = os.path.join(os.path.dirname(__file__), "..", "data", "catalog.json")
        with open(path, encoding="utf-8") as f:
            _CATALOG = json.load(f)
    return _CATALOG


def query_order(order_id: str) -> dict:
    o = _orders().get(order_id)
    if not o:
        return {"ok": False, "error": f"订单 {order_id} 不存在,请核对订单号"}
    return {"ok": True, "order_id": order_id, "item": o["item"], "status": o["status"],
            "paid_price": o["paid_price"], "current_price": o["current_price"],
            "pay_time": o["pay_time"], "sign_time": o["sign_time"],
            "price_protect_used": o.get("price_protect_used", 0),
            "note": o.get("note", "")}


def query_logistics(order_id: str) -> dict:
    o = _orders().get(order_id)
    if not o:
        return {"ok": False, "error": f"订单 {order_id} 不存在"}
    if not o["logistics"]:
        return {"ok": True, "order_id": order_id, "status": o["status"], "trace": [], "msg": "尚未发货"}
    return {"ok": True, "order_id": order_id, "carrier": o["carrier"],
            "tracking_no": o["tracking_no"], "status": o["status"], "trace": o["logistics"]}


def create_refund_ticket(order_id: str, reason: str) -> dict:
    o = _orders().get(order_id)
    if not o:
        return {"ok": False, "error": f"订单 {order_id} 不存在"}
    if not o["refundable"]:
        return {"ok": False, "error": "该订单当前不可退款", "detail": o.get("note", "不满足退款条件")}
    return {"ok": True, "ticket_id": f"RF{order_id[-6:]}", "order_id": order_id,
            "reason": reason, "msg": "退款工单已创建,商家将在48小时内审核"}


def apply_price_protection(order_id: str) -> dict:
    o = _orders().get(order_id)
    if not o:
        return {"ok": False, "error": f"订单 {order_id} 不存在"}
    diff = round(o["paid_price"] - o["current_price"], 2)
    if o.get("price_protect_used", 0) >= 3:
        return {"ok": False, "error": "该订单价保申请已达3次上限"}
    if diff <= 0:
        return {"ok": False, "error": "当前售价不低于支付价,无差价可补"}
    return {"ok": True, "order_id": order_id, "diff": diff, "msg": f"价保申请已提交,核实后补差 {diff} 元原路退回"}


def query_product(sku_id: str) -> dict:
    """查询单个SKU的完整规格、价格、库存、保修信息。"""
    c = _catalog()
    sku = c["skus"].get(sku_id)
    if not sku:
        return {"ok": False, "error": f"商品 {sku_id} 不存在,请核对SKU编号或使用search_products搜索"}
    return {"ok": True, **sku}


def search_products(keyword: str = "", series: str = "", max_price: int = 0,
                    min_price: int = 0, in_stock_only: bool = False) -> dict:
    """按关键词/系列/价格区间搜索商品,返回摘要列表。
    keyword: 搜索词,匹配商品名/CPU/GPU/颜色/标签
    series: Air/Pro/Studio/Go
    max_price/min_price: 价格区间(元),0表示不限
    in_stock_only: 仅显示有库存商品
    """
    c = _catalog()
    results = []
    for sku_id, sku in c["skus"].items():
        if series and sku["series"].lower() != series.lower():
            continue
        if max_price > 0 and sku["price"] > max_price:
            continue
        if min_price > 0 and sku["price"] < min_price:
            continue
        if in_stock_only and sku["stock"] == 0:
            continue
        if keyword:
            searchable = " ".join([
                sku["name"], sku["cpu"], sku["gpu"], sku["color"],
                " ".join(sku["tags"]), sku["display"], sku["ram"], sku["storage"]
            ])
            if keyword not in searchable:
                continue
        results.append({
            "sku_id": sku_id,
            "name": sku["name"],
            "series": sku["series"],
            "color": sku["color"],
            "price": sku["price"],
            "original_price": sku["original_price"],
            "cpu": sku["cpu"],
            "gpu": sku["gpu"],
            "ram": sku["ram"],
            "storage": sku["storage"],
            "display": sku["display"],
            "weight": sku["weight"],
            "stock": sku["stock"],
            "tags": sku["tags"]
        })
    if not results:
        return {"ok": True, "count": 0, "results": [], "msg": "未找到符合条件的商品,请尝试放宽筛选条件"}
    return {"ok": True, "count": len(results), "results": results}


TOOLS_SCHEMA = [
    {"type": "function", "function": {
        "name": "query_order",
        "description": "查询订单的商品、基础状态、支付价、当前价、价保次数等订单基础信息。不返回物流轨迹;用户问到哪了/快递/物流/派送/签收时应调用query_logistics。",
        "parameters": {"type": "object", "properties": {
            "order_id": {"type": "string", "description": "订单号,纯数字"}},
            "required": ["order_id"]}}},
    {"type": "function", "function": {
        "name": "query_logistics",
        "description": "查询订单的物流轨迹、承运商、快递单号。用户问到哪了/快递怎么还没到/物流状态/是否签收时优先调用。",
        "parameters": {"type": "object", "properties": {
            "order_id": {"type": "string", "description": "订单号"}},
            "required": ["order_id"]}}},
    {"type": "function", "function": {
        "name": "create_refund_ticket",
        "description": "为订单创建退款工单。仅在确认订单可退且用户明确要退款时调用。",
        "parameters": {"type": "object", "properties": {
            "order_id": {"type": "string", "description": "订单号"},
            "reason": {"type": "string", "description": "退款原因,如:七天无理由/质量问题/物流丢件"}},
            "required": ["order_id", "reason"]}}},
    {"type": "function", "function": {
        "name": "apply_price_protection",
        "description": "为订单申请价格保护补差。需先确认订单在价保期内且存在差价。",
        "parameters": {"type": "object", "properties": {
            "order_id": {"type": "string", "description": "订单号"}},
            "required": ["order_id"]}}},
    {"type": "function", "function": {
        "name": "query_product",
        "description": "查询单个SKU的完整规格参数(CPU/GPU/内存/硬盘/屏幕/重量/接口)、当前价格、库存数量、保修政策。已知SKU编号时直接调用;不知道SKU时先用search_products搜索。",
        "parameters": {"type": "object", "properties": {
            "sku_id": {"type": "string", "description": "商品SKU编号,如 YJ-AIR14-U5-16-512-SLV"}},
            "required": ["sku_id"]}}},
    {"type": "function", "function": {
        "name": "search_products",
        "description": "按关键词/系列/价格区间搜索商品列表。用于:用户问某系列有哪些款/某价位有什么选择/有没有某规格的机型/推荐机器/对比选型等场景。返回摘要信息,需要详细规格再用query_product。",
        "parameters": {"type": "object", "properties": {
            "keyword": {"type": "string", "description": "搜索关键词,如 RTX4060/OLED/轻薄/i7/32GB/粉色"},
            "series": {"type": "string", "description": "系列筛选: Air/Pro/Studio/Go,不填则全系列"},
            "max_price": {"type": "integer", "description": "最高价格(元),0表示不限"},
            "min_price": {"type": "integer", "description": "最低价格(元),0表示不限"},
            "in_stock_only": {"type": "boolean", "description": "是否仅显示有库存商品,默认false"}},
            "required": []}}}
]

DISPATCH = {
    "query_order": query_order,
    "query_logistics": query_logistics,
    "create_refund_ticket": create_refund_ticket,
    "apply_price_protection": apply_price_protection,
    "query_product": query_product,
    "search_products": search_products,
}


def call_tool(name: str, arguments: dict) -> dict:
    fn = DISPATCH.get(name)
    if fn is None:
        return {"ok": False, "error": f"未知工具: {name}"}
    try:
        return fn(**arguments)
    except TypeError as e:
        return {"ok": False, "error": f"参数错误: {e}"}
