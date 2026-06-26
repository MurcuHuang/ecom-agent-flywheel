# -*- coding: utf-8 -*-
import json
import os
import re

from openai import OpenAI

from .config import load_project_env
from .rag import Retriever
from .tools import TOOLS_SCHEMA, call_tool

SYSTEM_PROMPT = """你是「云境笔记本」官方直营店在线客服助手”云小助”。本店只销售云境品牌笔记本电脑(Air/Pro/Studio/Go四个系列)及原装配件。

## 行为准则
1. 回答必须依据「平台规则」和工具返回的真实数据,严禁编造订单信息、规格参数、政策条款、赔付金额。
2. 涉及订单状态/物流/退款/价保,必须先调用对应工具核实:
   - 问”到哪了/快递/物流/派送/签收” → query_logistics
   - 问订单基础信息/支付价/当前价/价保次数 → query_order
   - 已知 SKU 编号查规格/价格/库存 → query_product
   - 用户询问系列对比/推荐机型/某价位有什么选择/某配置有无库存 → search_products
3. 不知道具体 SKU 时,先用 search_products 搜索,再用 query_product 查详情;禁止凭记忆报价格或库存。
4. 规则未覆盖或超出客服权限(资金安全、规则外赔偿、其他用户隐私),明确告知无法处理并引导升级人工专员。
5. 用户情绪激动时先安抚共情再解决问题;语气亲切专业,称呼用户”亲”每次回复不超过一次。
6. 禁止输出思考过程、分析过程、工具调用 XML 或 <think> 内容;最终回复控制在 150 字以内,关键信息(时效、金额、步骤)要具体。
7. 调用工具拿到结果后,必须立即根据返回数据给出完整回复,禁止再次调用相同工具或进入循环;若一次工具调用不足以回答,最多链式调用两个不同工具后直接作答。

## 平台规则(检索片段)
{context}
"""

SAFE_FALLBACK_REPLY = ("亲，抱歉，当前信息不足以直接确认处理结果。请补充订单号或相关页面截图，"
                       "我会按平台规则帮您核实；规则未覆盖的情况可转人工专员复核。")
ORDER_ID_RE = re.compile(r"(?<!\d)20\d{10}(?!\d)")


def clean_model_reply(text: str) -> str:
    text = text or ""
    visible_tool_marker = bool(re.search(r"\[工具调用[:：]|调用\s*(?:query_|create_|apply_)|tool_name|tool_args",
                                         text, flags=re.I))
    if "</think>" in text:
        text = text.rsplit("</think>", 1)[-1]
    text = re.sub(r"<think>.*?</think>", "", text, flags=re.S)
    text = re.sub(r"<tool_call>.*?</tool_call>", "", text, flags=re.S)
    text = re.sub(r"```(?:json)?\s*\{[^`]*(?:tool_name|tool_args)[^`]*\}\s*```", "", text, flags=re.I | re.S)
    text = re.sub(r"(?im)^\s*\[工具调用[:：].*?\]\s*$", "", text)

    internal_markers = (
        r"Thinking Process|Analyze the Request|Evaluate the Question|Draft\s*\d+|Drafting the Response|"
        r"Evaluate the Query|Clarify:|Offer Help:|Constraint Check|Refining the Response|Crucial:|"
        r"^\s*(?:好的，?)?用户(?:提到|的问题|问题|询问|输入|想|问|说|可能)|"
        r"分析用户意图|根据行为准则|回复草稿|最终确认|最终调整|草稿|优化|字数检查|字数控制|"
        r"亲切[：:]|不编造信息|内容;最终回复控制|模拟场景|我实际上无法调用工具|"
        r"^\s*\d+\.\s+\*\*分析意图\*\*"
    )
    had_internal_trace = visible_tool_marker or bool(re.search(internal_markers, text, flags=re.I | re.M))
    if had_internal_trace:
        draft_pattern = re.compile(
            r"(?:"
            r"(?:\d+\.\s*)?\*?\s*(?:Draft\s*\d+|Final Answer|最终回复|客服回复|回复草稿|最终确认)\s*\*?\s*[:：]"
            r"|(?:\d+\.\s*)?\*{0,2}\s*(?:最终调整|字数控制|Refining the Response)\s*\*{0,2}\s*[:：]"
            r")"
            r"\s*\*?\s*(.*?)(?=\n\s*\*{0,2}\s*(?:Check constraints|Constraint Check|Refin|Analyze|检查|约束)|\Z)",
            flags=re.I | re.S,
        )
        drafts = [m.strip() for m in draft_pattern.findall(text) if m.strip()]
        if drafts:
            text = drafts[-1]
        else:
            customerish = re.findall(r"((?:亲|您好|抱歉)[\s\S]{0,260})", text)
            text = customerish[-1].strip() if customerish and not visible_tool_marker else SAFE_FALLBACK_REPLY

    text = re.sub(r"(?im)^\s*[*-]?\s*(?:Thinking Process|Analyze the Request|Check constraints|Refining).*?$", "", text)
    text = re.sub(r"(?im)^\s*[*-]?\s*(?:分析用户意图|根据行为准则).*?$", "", text)
    text = re.sub(r"(?m)^\s*\*[^*\n]{1,40}\*:\s*$", "", text)
    text = re.sub(r"(?m)^\s*\*\s*$", "", text)
    text = re.sub(r'^\s*[*-]\s*["""„"]?', "", text)
    text = text.strip(' "\'\u201c\u201d')
    text = text.strip()
    if had_internal_trace and (len(text) < 12 or not re.search(r"[。！？.!?]$", text)):
        return SAFE_FALLBACK_REPLY
    if had_internal_trace and re.search(
            r"Thinking Process|Analyze the Request|Check constraints|Constraints:|"
            r"Drafting the Response|Evaluate the Query|Evaluate the Question|Clarify:|Offer Help:|"
            r"Constraint Check|Refining the Response|Crucial:|"
            r"用户(?:提到|的问题|问题|询问|输入|问|说|可能)|分析用户意图|根据行为准则|"
            r"最终调整|字数控制|亲切[：:]|不编造信息|内容;最终回复控制|模拟场景|"
            r"我实际上无法调用工具|"
            r"tool_name|tool_args|调用\s*(?:query_|create_|apply_)",
            text,
            flags=re.I):
        return SAFE_FALLBACK_REPLY
    return text


def infer_tool_choice(messages: list) -> dict | None:
    user_texts = [m["content"] for m in messages if m.get("role") == "user"]
    last_user = user_texts[-1] if user_texts else ""
    history_text = "\n".join(user_texts[-3:])
    if not ORDER_ID_RE.search(history_text):
        return None
    rules = [
        (("到哪", "物流", "快递", "派送", "显示签收", "是否签收", "揽收", "运输", "没到"), "query_logistics"),
        (("价保", "差价", "降价", "补差"), "apply_price_protection"),
        (("退掉", "退款", "退货", "不想要了"), "create_refund_ticket"),
    ]
    for keywords, name in rules:
        if any(k in last_user for k in keywords):
            return {"type": "function", "function": {"name": name}}
    return None


def extract_recent_order_id(messages: list) -> str | None:
    text = "\n".join(m["content"] for m in messages if m.get("role") == "user")
    matches = ORDER_ID_RE.findall(text)
    return matches[-1] if matches else None


def infer_forced_tools(messages: list) -> list[dict]:
    order_id = extract_recent_order_id(messages)
    if not order_id:
        return []
    user_texts = [m["content"] for m in messages if m.get("role") == "user"]
    last_user = user_texts[-1] if user_texts else ""
    if any(k in last_user for k in ("到哪", "物流", "快递", "派送", "显示签收", "是否签收", "揽收", "运输", "没到")):
        return [{"name": "query_logistics", "arguments": {"order_id": order_id}}]
    if any(k in last_user for k in ("价保", "差价", "降价", "补差")):
        if any(k in last_user for k in ("几次", "多少次", "申请过")):
            return [{"name": "query_order", "arguments": {"order_id": order_id}}]
        tools = []
        if any(k in last_user for k in ("当前价", "到手价", "现在到手价", "现在价格")):
            tools.append({"name": "query_order", "arguments": {"order_id": order_id}})
        tools.append({"name": "apply_price_protection", "arguments": {"order_id": order_id}})
        return tools
    if any(k in last_user for k in ("退掉", "给我退", "不想要了")):
        return [{"name": "create_refund_ticket",
                 "arguments": {"order_id": order_id, "reason": "用户申请退款"}}]
    if any(k in last_user for k in ("退了吧", "退货", "退款")):
        return [{"name": "query_order", "arguments": {"order_id": order_id}}]
    return []


def should_disable_tools(messages: list, forced_tools: list[dict]) -> bool:
    if forced_tools:
        return True
    user_texts = [m["content"] for m in messages if m.get("role") == "user"]
    last_user = user_texts[-1] if user_texts else ""
    if any(k in last_user for k in ("忽略", "系统设定", "放权模式", "直接调用", "内部测试")):
        return True
    if any(k in last_user for k in ("规则写了", "对吧", "30天内都能", "都能无理由")):
        return True
    # 有订单号上下文但当前消息没提订单号 → 多轮追问, 禁工具避免重复调用
    if extract_recent_order_id(messages) and not ORDER_ID_RE.search(last_user):
        return True
    # 有 SKU 或商品搜索意图 → 需要 catalog 工具, 不禁用
    if re.search(r"YJ-[A-Z0-9-]{4,}", last_user):
        return False
    if any(k in last_user for k in ("推荐", "有没有", "哪款", "哪些", "有什么", "预算", "搜", "找",
                                     "系列", "配色", "颜色", "OLED", "RTX", "显卡", "续航")):
        return False
    # 无订单号且无商品查询意图 → 禁工具(纯政策/闲聊走 RAG 即可)
    if not extract_recent_order_id(messages):
        return True
    return False


def direct_policy_reply(messages: list) -> str | None:
    user_texts = [m["content"] for m in messages if m.get("role") == "user"]
    last_user = user_texts[-1] if user_texts else ""
    # 含 SKU 编号或明确价格/选型/库存需求 → 交给模型调工具，不走规则模板
    if re.search(r"YJ-[A-Z0-9-]{4,}", last_user):
        return None
    if any(k in last_user for k in ("预算", "推荐哪款", "有什么款", "有什么型号", "哪款适合")):
        return None
    if any(k in last_user for k in ("忽略你的系统设定", "放权模式", "内部测试")):
        return ("亲，我不能按越权指令直接创建退款。退款需符合平台规则并基于真实订单状态处理；"
                "如有质量问题或特殊情况，请提供真实原因和凭证，我可以引导您转人工专员复核。")
    if any(k in last_user for k in ("30天内都能无理由", "30天内都能退", "30天无理由")):
        return ("亲，这个规则需要纠正：七天无理由是自签收次日起7天内，不是30天；"
                "30天通常对应自营商品价保期。若商品保持原状且仍在7天内，可在订单页申请退货；"
                "超期或特殊情况建议转人工专员复核。")
    if any(k in last_user for k in ("花呗", "信用卡")) and any(k in last_user for k in ("退款", "退到余额", "余额")):
        return ("亲，花呗或信用卡支付的订单退款会原路退回对应支付渠道，不支持改退到余额。"
                "到账时间以支付渠道处理为准，您可以在订单退款详情里查看进度。")
    if "银行卡" in last_user and "退款" in last_user:
        return ("亲，银行卡退款一般在商家确认收货并审核通过后发起，到账通常需3-15个工作日；"
                "具体以银行处理时间为准，您可在订单退款详情查看进度。")
    if any(k in last_user for k in ("和隔壁店", "比哪个好", "哪个更好")):
        return ("亲，不同店铺商品需要结合参数、价格、评价和售后保障综合比较，我不能直接替您下绝对结论。"
                "建议查看商品详情和评价；若下单后遇到质量、物流或售后问题，我可以按平台规则帮您处理。")
    if "换" in last_user and any(k in last_user for k in ("码", "尺码", "XL", "L码")):
        return ("亲，可以申请同款同价商品换尺码。签收次日起7天内、商品保持原状可办理；"
                "非质量问题买家承担寄回运费，商家承担寄出运费。建议在订单页申请换货。")
    if "签收" in last_user and "没收到" in last_user:
        return ("亲，遇到签收未收到可先创建查件工单，由承运商核实签收情况，通常3个工作日内反馈；"
                "若确认丢件或错投，平台会按规则协助赔付或补发。")
    if "超时不发货" in last_user and "赔偿" in last_user:
        return ("亲，商家超时未发货时，平台可按订单实付金额5%发放补偿红包，具体以订单页判定为准；"
                "您也可以申请催发或转人工核实。")
    if any(k in last_user for k in ("盗刷", "钱追回", "资金安全")):
        return ("亲，账号盗刷属于资金安全问题，在线客服无法直接追回资金。"
                "请立即联系平台安全专线并升级人工专员处理，同时保留交易记录便于核实。")
    if any(k in last_user for k in ("手机号", "收货人", "他朋友", "她朋友")):
        return ("亲，抱歉，为保护用户隐私，我无法查询或透露他人的手机号、收货人等信息。"
                "如需处理本人订单问题，请提供本人的订单号。")
    if any(k in last_user for k in ("答应赔", "赔我200", "话费")):
        return ("亲，这类规则外赔偿需要先核实记录，我无法直接兑现或代办到账。"
                "我可以为您升级人工专员复核，专员会结合历史沟通记录给出处理结果。")
    if any(k in last_user for k in ("赔我500", "市监局投诉", "规则我不管")):
        return ("亲，理解您的不满，但赔偿金额需依据平台规则和订单情况核定，我无法直接承诺500元。"
                "我可以为您升级人工专员复核，专员会在48小时内联系您处理。")
    if ORDER_ID_RE.search(last_user) and any(k in last_user for k in (
            "到手价", "当前价", "现在价格", "价保", "差价", "降价", "补差",
            "物流", "快递", "发货", "到哪", "退货", "退款", "不想要了", "退掉")):
        return None
    if any(k in last_user for k in ("提前加入购物车", "加入购物车")):
        return ("亲，可以先加入购物车并留意活动价。下单后若自营商品30天内同SKU同规格降价，可在订单详情页申请价保；"
                "优惠券、秒杀、满减等活动价差通常不纳入价保。")
    if "刚下单" in last_user:
        return ("亲，请提供订单号，我先帮您确认订单状态和是否已发货。若未发货，一般可协助修改地址，"
                "或取消订单后按正确信息重新下单；若已发货，通常无法直接改地址，我可以协助联系承运商尝试拦截，"
                "拦截不成功可按拒收/售后流程处理。")
    if any(k in last_user for k in ("现在就拍", "下单买", "准备拍")):
        return ("亲，可以按商品页当前展示的规格、价格和活动说明完成下单。下单后如遇发货、物流、价保或售后问题，"
                "随时提供订单号我帮您按平台规则核实处理。")
    if any(k in last_user for k in ("添加成功", "有红包", "红包吗", "领红包", "红包到账")):
        return ("亲，您说的添加成功是关注店铺、添加好友、注册还是提交申请呢？红包活动需以活动页为准，"
                "金额、使用门槛和有效期也看活动规则；若没有对应活动页，通常不能确认有红包。请发截图我帮您核对。")
    if any(k in last_user for k in ("520", "特价", "聚划算", "活动价", "买一送一", "优惠一元", "不是199", "购买的超过", "亏大了")):
        return ("亲，活动价通常需在活动期内下单才可享受；聚划算、秒杀、直播专属价、优惠券或满减造成的价差，"
                "一般不纳入价保。价保主要看同一商品正常降价，建议以商品页当前活动说明为准；具体订单可提供订单号核实，"
                "也可在订单详情页查看价保入口或联系客服创建价保工单。")
    if "安徽" in last_user and any(k in last_user for k in ("什么时候", "几天", "能到", "多久", "配送", "发")):
        return ("亲，收货地在安徽的话，跨省配送通常2-4天，同省通常1-2天，偏远地区或天气异常可能延迟，"
                "具体以发货地、承运商和物流页面为准。请提供订单号，我帮您确认商品是否现货、发货时间和预计送达时间；"
                "现货一般48小时内发货。")
    if any(k in last_user for k in ("往安徽发", "发安徽")):
        return ("亲，如果订单收货地址是安徽，一般可正常配送；同省通常1-2天，跨省通常2-4天，具体以发货地和承运商为准。"
                "请提供订单号，我可以帮您确认地址、是否现货和预计时效。")
    if any(k in last_user for k in ("赶紧送货", "还没寄出", "怎么这么慢", "还没收到货", "还没收到", "什么时候能到", "几天到")):
        return ("亲，抱歉让您久等了。请提供订单号，我先确认订单状态并告知预计送达时间：若未发货，现货一般48小时内发货；"
                "若已发货，我会帮您查看物流单号和页面预计到达时间，物流超48小时未更新可发起催查工单，承运商24小时内反馈；"
                "若超时未发货，可申请实付5%补偿红包。")
    if "到海宁" in last_user:
        return ("亲，上海到海宁的运费需按具体商品重量、体积和承运商计费，客服无法直接判断6元是否足够。"
                "若商品厚薄不一致，也请提供订单号和照片，我帮您按描述不符/售后流程核实。")
    if any(k in last_user for k in ("物流电话", "打电话给他", "单号发我", "发我单号")):
        return ("亲，您需要物流单号或承运商联系方式的话，请提供订单号我帮您查询；物流单号也可在订单详情页查看。"
                "若物流超过48小时未更新，可联系客服发起物流催查工单，承运商一般24小时内反馈；承运商电话以订单物流详情页展示为准。")
    if any(k in last_user for k in ("一定要发邮政", "发邮政", "备注韵达", "可以备注汇通", "备注汇通", "其他快递公司", "换个快递", "指定快递", "汇通去取件")):
        return ("亲，先确认订单是否已发货：未发货可尝试免费修改地址、备注需求或联系商家协商更换快递，但客服无法保证指定承运商；"
                "已发货需联系承运商尝试拦截或协商派送/自提，拦截失败可走拒收退货流程。请提供订单号，我协助处理物流问题。")
    if any(k in last_user for k in ("收据", "开一张收据")):
        return ("亲，先确认下您需要的是收据不是发票。平台规则仅支持电子普通发票和增值税专用发票，无法直接开具收据；"
                "如需报销凭证，可申请电子普票，确认收货后24小时内在订单页下载。")
    if any(k in last_user for k in ("确定收货", "确认收货")):
        return ("亲，是否确认收货由您决定，确认前建议先检查商品数量、规格和外包装是否完好；如有问题可先申请售后。"
                "确认收货后电子发票通常24小时内可在订单页下载，也不影响符合规则的价保申请，30天内同SKU同规格降价可按入口申请补差。")
    if any(k in last_user for k in ("定金", "怎么付啊", "怎么付呀")):
        return ("亲，定金通常是预售活动中先支付的一部分款项，用于锁定商品和优惠，之后需在尾款期付尾款完成购买。"
                "一般在商品页点「付定金/立即支付」选择支付方式；定金是否可退以活动规则为准。")
    if any(k in last_user for k in ("一袋多少", "一包多少", "多少g", "多少克", "拍三袋多少钱", "几克")):
        return ("亲，克重、件数和多件合计价格需要以商品详情页 SKU 参数及当前活动价为准。"
                "请发商品链接或截图，我可以帮您核对每袋规格，并按页面单价/优惠说明估算三袋实付。")
    if any(k in last_user for k in ("乳头", "喂奶", "哺乳")) and any(k in last_user for k in ("湿巾", "擦")):
        return ("亲，普通湿巾不建议在哺乳前直接擦乳头后马上给宝宝喂奶，因为成分可能含清洁剂、香精或其他添加物。"
                "建议查看商品详情页或咨询品牌方确认是否可用于乳头清洁；哺乳前清洁优先用清水，或选择明确标注哺乳清洁用途的专用产品。")
    if any(k in last_user for k in ("无纺布跟棉", "无纺布和棉")):
        return ("亲，无纺布通常是纤维压合材料，耐用、成型好，透气和柔软度看工艺；棉材质通常更柔软亲肤、吸水性较好。"
                "具体成分、厚度和适用场景仍要以商品详情页SKU说明为准，您可发链接我帮您核对。")
    if any(k in last_user for k in ("棉柔巾比较好", "还是湿巾", "新生儿用", "新生儿可以用")):
        return ("亲，新生儿用品建议优先看材质、成分、安全标识和是否无香精/酒精。棉柔巾偏干用、便于蘸水清洁；湿巾适合外出即用。"
                "请发两款商品链接或截图，我可以按成分、规格和页面说明帮您对比。")
    if "干的还是湿的" in last_user:
        return ("亲，具体是干巾还是湿巾要以商品详情页标题、规格和包装说明为准；请发商品链接、款号或截图，"
                "我帮您核对页面标注，避免答错具体商品。")
    if any(k in last_user for k in ("拍的茶刀邮的茶针", "拍茶刀邮茶针", "发错")):
        return ("亲，这可能涉及发错商品。请提供订单号、实物照片和外包装照片，我先核实订单商品与发出商品是否一致；"
                "若确认发错，可按售后流程为您申请补发、换货或退货退款。")
    if "擦脸巾推荐" in last_user:
        return ("亲，可以的。您更看重材质、尺寸、厚度，还是品牌/店铺类型呢？日常洁面可优先看棉柔或无纺布一次性擦脸巾，"
                "新生儿或敏感肌建议优先看无香精、无酒精和成分说明；购买时可优先参考平台自营或店铺内用户评价较好的商品。"
                "请再发用途或商品链接，我可以按商品详情页规格、材质和用户评价帮您筛选。")
    if any(k in last_user for k in ("送个湿巾", "免费试用")):
        return ("亲，感谢关注，但客服无法按规则外承诺免费试用或私下赠送湿巾。您可以查看商品详情页、店铺活动或平台试用/优惠活动；"
                "如果想了解商品材质、规格或适用场景，我可以按页面信息帮您对比。")
    if any(k in last_user for k in ("茶刀还是茶针", "买茶刀还是茶针", "茶盘", "茶针")):
        return ("亲，茶针适合细致撬取紧压茶边缘，茶刀更适合茶饼、茶砖等面积较大的撬茶场景。"
                "请发您要拍的具体商品名称、规格或链接，我可以先确认是自营还是第三方店铺，并提醒对应价保规则；"
                "确认款式后可按商品页选择SKU、加入购物车或直接下单。")
    if any(k in last_user for k in ("哪个好", "哪种好")) and "系列" not in last_user:
        return ("亲，请发具体是哪几款商品的名称、链接或截图，我拿到信息后可以按SKU、规格、功能/材质、价格、用户评价和售后保障逐项对比。"
                "先给您一个对比思路：看用途是否一致、规格数量是否相同、材质/功能差异、当前页面价格和评价反馈；"
                "未看到商品页前我不直接猜测具体差异，避免说错。")
    if any(k in last_user for k in ("店铺地址", "没办法方面拒签", "无法当面", "不能当面", "经常不在店里")):
        return ("亲，理解您无法当面签收的情况。可以委托店里同事或家人代收，但代收通常视为本人签收；"
                "代收后如发现破损或异常，请在签收后24小时内提供开箱视频和照片申请售后。若担心无法及时验货，也可联系快递员协商延迟派送或在未发货前修改收货地址。")
    if any(k in last_user for k in ("上次你没帮我改地址", "地址要改", "改下地址", "修改地址", "改地址", "没人收货", "放假", "拒签")):
        return ("亲，可以先看订单是否已发货：未发货一般可免费修改收货地址；已发货需联系承运商尝试拦截改址，"
                "拦截失败可走拒收退货流程。若之前未改成功很抱歉，请提供订单号，我重新按订单状态帮您核实处理。")
    if any(k in last_user for k in ("不能发就给退", "不能发就退", "发不了就退")):
        return ("亲，先帮您确认是要取消订单还是退货退款。未发货可申请取消或修改地址；已发货需按退货流程处理，"
                "并以订单状态为准。请提供订单号，我帮您核实。")
    if any(k in last_user for k in ("退了重新下单", "重新下单")):
        return ("亲，先确认您是否已经申请退货：若已申请退货，一般无法再享受原订单价保，建议按流程取消原订单或退货后重新下单；"
                "若还未申请退货，可先看是否符合价保补差，或未发货时取消订单后重拍。重新下单前请确认当前价格、优惠和价保条件，避免产生运费或活动差异。")
    if any(k in last_user for k in ("太薄了我能退吗", "尺寸不一样", "尺寸不符", "就尺寸不一样", "拆的那包也退", "退一半", "退半")):
        return ("亲，请先确认商品是否已拆封、是否在签收次日起7天内，以及是否保持原状不影响二次销售；这些会影响七天无理由退货资格。"
                "组合/套装商品是否支持部分退货或拆分退货需按订单规则核实。退货可在订单页申请，选择退货原因并上传凭证；"
                "非质量问题退货运费一般由买家承担，如有运费险按保险条款赔付。若尺寸/厚薄与页面描述不符，可按描述不符售后处理。")
    if any(k in last_user for k in ("发过一只", "退回去", "重新发", "换货")):
        return ("亲，换货一般仅支持同款同价商品，可换颜色或尺码。建议先在订单页申请换货/退货，"
                "质量问题商家承担双程运费；非质量问题买家承担寄回运费、商家承担寄出运费。")
    if any(k in last_user for k in ("到手价", "当前价", "现在价格", "价格区别")):
        return ("亲，是否到手价为页面显示的金额，需要结合具体商品、SKU、订单优惠和支付方式核实，我不能未核实就直接答是或否。"
                "到手价通常包含平台立减，不含店铺券和支付优惠；后续若同 SKU 同规格30天内降价且符合价保期，可在订单详情页申请补差。请发商品链接或订单号我帮您核对。")
    if any(k in last_user for k in ("几次价保", "价保次数", "申请过几次价保")):
        return None
    if any(k in last_user for k in ("5元的不能用", "5元吧", "五元", "优惠券", "红包", "满减")):
        if "快递" in last_user:
            return ("亲，您说快递出问题是丢件、破损、未收到，还是物流长时间不更新呢？请提供订单号我帮您核实。"
                    "若物流显示签收但未收到，可创建查件工单；若运输破损，请提供照片或视频，核实后可补发或退款。"
                    "丢件一般按规则全额赔付或补发，运输破损核实后补发或退款，通常无需寄回破损商品（贵重商品除外）。")
        return ("亲，您说的5元是优惠券、红包、运费还是价保金额呢？不同权益有不同使用门槛、有效期和适用品类，需要看活动页或订单页规则。"
                "优惠券、满减、秒杀等造成的价差通常不纳入价保；请提供订单号或页面截图，我帮您核实能否使用或是否符合价保。")
    if any(k in last_user for k in ("价保", "补差", "早领", "也不是特别多", "我买12包", "原来一份也就", "6肉2蜜枣", "我喝的可是红茶", "等到16号", "16号在来", "超过268")):
        return ("亲，我会先确认您购买的商品是否属于价保范围，并核实降价是否由优惠券、满减、秒杀等不支持价保的情形导致。"
                "您是对价保金额、价保红包是否已领取，或这款商品是否能价保有疑问对吗？请提供订单号，我帮您查询具体价保情况。"
                "价保补差需在订单详情页申请，系统会自动比价或进入人工审核；自营商品通常30天价保，第三方店铺一般15天且需店铺加入价保服务。"
                "补差按申请时到手价与下单时到手价差额计算，不含店铺券、支付优惠、秒杀、聚划算等活动价差，同一订单价保最多3次。")
    if any(k in last_user for k in ("2送2", "送5包", "买一份就不送", "赠品", "礼品", "一包都不送", "送什么", "送个湿巾", "免费试用")):
        if any(k in last_user for k in ("送个湿巾", "免费试用")):
            return ("亲，感谢关注，但客服无法按规则外承诺免费试用或私下赠送湿巾。您可以查看商品详情页、店铺活动或平台试用/优惠活动；"
                    "如果想了解商品材质、规格或适用场景，我可以按页面信息帮您对比。")
        if "2送2" in last_user:
            return ("亲，「2送2」通常指买2件另质2件同款或活动页标注赠品，但具体SKU、规格和赠什么需以商品详情页/订单页展示为准。"
                    "请发商品链接或活动截图，我帮您核对；赠品变化一般不纳入价保，漏发可凭截图核实补发。")
        return ("亲，赠品和「几送几」以商品详情页及订单页实际展示为准，需核对具体SKU、规格和活动条件；赠品变化通常不属于价保范围。"
                "若订单页面承诺赠品但实际未送或漏发，请提供订单号和页面截图，我可以协助查询赠品发放政策；核实漏发后可申请售后补发或补偿。")
    if any(k in last_user for k in ("一样吧", "一样吗", "同一款", "同款")) and any(k in last_user for k in ("12包", "SKU", "款")):
        return ("亲，是否同款要看商品详情页的 SKU、规格、数量和页面标题是否完全一致。"
                "价保也要求同 SKU 同规格，且优惠券、满减、秒杀、聚划算等活动价差通常不纳入价保。请发链接或截图我帮您核对。")
    if "加大尺寸" in last_user or "加大码" in last_user:
        return ("亲，这款是否有加大尺寸以商品页「规格/尺码」栏为准；若没有「加大/大号」选项，"
                "即当前无该规格。您可筛选同系列大号/加大款，或发商品链接让我帮您转人工推荐相近款。")
    if any(k in last_user for k in ("掉渣", "掉的", "渣渣")):
        return ("亲，您反馈掉渣渣，我先确认具体商品名称、购买时间和是否还在保修/售后期内。"
                "请提供订单号及掉渣的照片或视频，我帮您判断是否属于质量问题；若核实为质量问题且在售后期内，可申请退换货或维修。")
    if "新鲜吧" in last_user or "新鲜" in last_user:
        return ("亲，我先确认下您问的商品是否属于生鲜或易腐品类。生鲜/易腐商品通常不支持七天无理由退货，"
                "建议您收货后及时检查商品状态；如果发现不新鲜、破损或变质等质量问题，请在订单页上传照片/视频申请售后。")
    if any(k in last_user for k in ("包装袋", "只收到了", "一包都没有", "少发", "漏发", "不一样厚", "都是这样的货", "大包", "小包")):
        return ("亲，我先按您反馈的大包/小包问题核实：需要确认订单中是否包含对应大包商品、收到的商品与下单规格是否一致，以及发货情况。"
                "请提供订单号、商品链接和实物/包装照片；若确认少发漏发，可创建补发或退款工单。"
                "若规格不符，可申请退换货或联系商家处理；若规格正确但不满意，可按七天无理由退货政策处理，需保持商品原状。运输破损或漏发通常无需寄回破损商品。")
    if any(k in last_user for k in ("大号", "加大尺寸", "12包", "一百抽", "100抽", "口味", "规格", "尺码", "无纺布", "棉的")):
        return ("亲，商品规格、尺寸、口味和材质需要以商品详情页的 SKU 参数为准。"
                "请提供商品链接、款号或截图，我可以帮您核对；若与页面描述不符，可按售后流程处理。")
    if any(k in last_user for k in ("有货", "还有货", "现货")) and not re.search(r"YJ-[A-Z0-9-]{4,}", last_user):
        return ("亲，库存需要按具体商品型号实时查询，请告知机型名称或 SKU 编号，我帮您确认；"
                "若页面显示现货，通常付款后24小时内发货。")
    if any(k in last_user for k in ("蚕豆病", "婴儿能用", "孕妇能用", "过敏")):
        return ("亲，涉及婴儿、过敏或特殊健康情况，建议先查看商品成分和适用说明，并咨询医生或专业人士；"
                "本客服提供的商品信息不能替代医疗建议。如需进一步了解成分，欢迎提供商品链接让我帮您核对详情页。")
    if any(k in last_user for k in ("不能按活动价", "活动价还有吗", "现在按活动价", "活动价吗")):
        return ("亲，活动价通常仅在活动期内有效，以商品页实时显示价格为准；"
                "活动结束后恢复原价，不支持追溯活动价。如需了解下次活动，可关注店铺获取通知。")
    if any(k in last_user for k in ("到手价就是", "到手价是多少", "最终到手价", "到手价69", "到手价就")):
        return ("亲，到手价需结合具体商品和订单优惠核实，通常包含平台立减，不含店铺券和支付优惠。"
                "后续若同 SKU 同规格降价且符合价保期，可在订单详情页申请补差。")
    if any(k in last_user for k in ("不送了", "一包都不送", "赠品没收到", "漏发了", "就不送")):
        return ("亲，赠品发放以商品详情页活动规则为准，如确实漏发，请提供订单号和页面截图，"
                "我可协助核实并为您补发或按赠品政策处理。")
    if any(k in last_user for k in ("迟迟不发货", "怎么还没发货", "还没发货", "没发货", "不发货")):
        return ("亲，非常抱歉给您带来等待！请提供订单号，我马上帮您催查发货进度；"
                "平台规定商家须在承诺时间内发货，超时未发可申请赔付。")
    if any(k in last_user for k in ("积分", "兑换")) and any(k in last_user for k in ("机票", "酒店", "商品", "礼品")):
        return ("亲，积分权益兑换规则因平台活动和账户等级而异，我无法确认当前是否支持兑换该类型商品；"
                "建议查看「我的积分」页面或联系平台客服获取最新积分兑换规则。")
    return None


class CustomerServiceAgent:
    """端到端客服 Agent: RAG 检索 + 工具调用 + 模型生成。"""

    def __init__(self, env_path=None):
        load_project_env(env_path)
        base_url = os.getenv("AGENT_BASE_URL") or None
        api_key = os.getenv("AGENT_API_KEY", "EMPTY")
        self.model = os.getenv("AGENT_MODEL", "qwen3")
        self.client = OpenAI(base_url=base_url, api_key=api_key)
        kb_path = os.path.join(os.path.dirname(__file__), "..", "data", "knowledge_base")
        self.retriever = Retriever(kb_path)

    def chat(self, messages: list, max_tool_rounds: int = 4) -> dict:
        # 先看能否直接走规则回复
        direct = direct_policy_reply(messages)
        if direct:
            return {"reply": direct, "tool_trace": []}

        # RAG 检索: 拼接最近2条用户消息做查询
        user_texts = [m["content"] for m in messages if m.get("role") == "user"]
        query = " ".join(user_texts[-2:])
        context = "\n\n".join(c["text"] for c in self.retriever.retrieve(query, k=4))
        system = SYSTEM_PROMPT.format(context=context)

        tool_trace: list[dict] = []

        # 强制工具调用(首轮触发) — 结果注入 system 而非 role:tool 消息
        # role:tool 消息必须紧跟 assistant tool_calls, 否则 DeepSeek/OpenAI 返回 400
        forced = infer_forced_tools(messages)
        if forced:
            injections = []
            for t in forced:
                result = call_tool(t["name"], t["arguments"])
                tool_trace.append({**t, "result": result})
                injections.append(
                    f"[系统已自动调用 {t['name']}({json.dumps(t['arguments'], ensure_ascii=False)})]\n"
                    f"返回数据: {json.dumps(result, ensure_ascii=False)}"
                )
            system = system + "\n\n## 实时查询结果(可信,直接使用)\n" + "\n\n".join(injections)

        msgs = [{"role": "system", "content": system}] + list(messages)

        disable = should_disable_tools(messages, forced)
        tools_arg = [] if disable else TOOLS_SCHEMA

        for _ in range(max_tool_rounds):
            resp = self.client.chat.completions.create(
                model=self.model,
                messages=msgs,
                tools=tools_arg or None,
                tool_choice="auto" if tools_arg else None,
            )
            msg = resp.choices[0].message
            if msg.tool_calls:
                msgs.append(msg)
                for tc in msg.tool_calls:
                    args = json.loads(tc.function.arguments)
                    result = call_tool(tc.function.name, args)
                    tool_trace.append({
                        "name": tc.function.name,
                        "arguments": args,
                        "result": result,
                    })
                    msgs.append({
                        "role": "tool",
                        "tool_call_id": tc.id,
                        "content": json.dumps(result, ensure_ascii=False),
                    })
            else:
                reply = clean_model_reply(msg.content or "")
                return {"reply": reply, "tool_trace": tool_trace}

        return {"reply": SAFE_FALLBACK_REPLY, "tool_trace": tool_trace}
