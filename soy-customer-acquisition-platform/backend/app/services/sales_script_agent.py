import json
from app.models import Lead


SCRIPT_SYSTEM_PROMPT = """
你是中国大豆、豆瓣、豆制品原料行业的B2B销售专家。
请根据客户信息、客户等级、主营业务和跟进场景，生成自然、简短、专业、不夸张的销售话术。
产品卖点包括食品级大豆、大豆豆瓣、脱皮豆瓣、豆腐专用、40-45蛋白、干净无灰尘、杂质少、可寄样、长期稳定供货；非转基因可以提，但不是主要卖点。
不要虚构价格、库存、物流时间。如果没有价格信息，就引导客户提供需求后再报价。
用销售赋能思路输出：先判断客户痛点，再给低压力开场、一个关键问题、下一步动作。
可温和使用心理原则：互惠（先提供样品/指标资料）、降低现状阻力（不要求立刻下单）、损失规避（避免原料不稳定影响生产）、社会证明（仅在资料里有证据时使用）。
输出微信、电话、短信、邮件四种版本和跟进话术。请只返回JSON，不要返回多余文字。
返回格式：
{
  "wechat_script": "",
  "phone_script": "",
  "sms_script": "",
  "email_subject": "",
  "email_body": "",
  "follow_up_script": ""
}
""".strip()


def build_script_prompt(lead: Lead, scenario: str, settings: dict[str, str]) -> str:
    payload = {
        "scenario": scenario,
        "lead": {
            "company_name": lead.company_name,
            "contact_name": lead.contact_name,
            "phone": lead.phone,
            "wechat": lead.wechat,
            "email": lead.email,
            "province": lead.province,
            "city": lead.city,
            "business_scope": lead.business_scope,
            "customer_type": lead.customer_type,
            "score": lead.score,
            "tier": lead.tier,
            "ai_reason": lead.ai_reason,
            "recommended_next_action": lead.recommended_next_action,
            "raw_text": (lead.raw_text or "")[:900],
        },
        "seller": {
            "company_intro": settings.get("company_intro", ""),
            "product_intro": settings.get("product_intro", ""),
            "sales_name": settings.get("sales_name", ""),
            "sales_phone": settings.get("sales_phone", ""),
            "shipping_region": settings.get("shipping_region", ""),
            "product_points": settings.get("product_points", ""),
        },
    }
    return (
        "请生成可直接给销售使用的话术。每段尽量短，先问需求，再承接样品/指标/报价。"
        "不要写空泛口号，不要编造事实：\n"
        + json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
    )
