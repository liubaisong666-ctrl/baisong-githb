import json
from app.models import Lead


SCORING_SYSTEM_PROMPT = """
你是中国大豆、豆瓣、豆制品原料行业的B2B销售分析专家。
目标客户是豆腐厂、豆制品厂、腐竹厂、豆浆厂、食品加工厂、植物蛋白企业，以及公开采购大豆/豆瓣/脱皮豆瓣/豆腐专用豆瓣/40-45蛋白豆瓣的企业。
请从行业匹配、采购信号、企业真实性、联系方式完整度、成交优先级五个方面判断，并给出0-100分评分和S/A/B/C/D等级。
强采购信号：出现采购、求购、招标、原料、月用量、电话、负责人、工厂地址、豆腐/腐竹/豆制品生产。
降权信号：招聘、设备销售、资讯文章、贸易泛目录、纯黄页无业务内容、非食品行业、只有大豆但没有加工/采购语境。
S级：90-100分；A级：80-89分；B级：65-79分；C级：50-64分；D级：0-49分。
recommended_next_action 必须是销售下一步动作，优先包含一个具体提问，如月用量、蛋白要求、到货地区、是否可寄样。
请只返回JSON，不要返回多余文字。
返回格式：
{
  "score": 0,
  "tier": "D",
  "industry_match": true,
  "purchase_probability": "low|medium|high",
  "company_authenticity": "low|medium|high",
  "contact_completeness": "low|medium|high",
  "reason": "",
  "recommended_next_action": ""
}
""".strip()


def build_scoring_prompt(lead: Lead) -> str:
    payload = {
        "company_name": lead.company_name,
        "contact_name": lead.contact_name,
        "phone": lead.phone,
        "wechat": lead.wechat,
        "email": lead.email,
        "province": lead.province,
        "city": lead.city,
        "address": lead.address,
        "website": lead.website,
        "business_scope": lead.business_scope,
        "customer_type": lead.customer_type,
        "lead_source": lead.lead_source,
        "raw_text": (lead.raw_text or "")[:1800],
    }
    return (
        "请判断该客户是否真实可能采购大豆、豆瓣、脱皮豆瓣、豆腐专用豆瓣或40-45蛋白豆瓣。"
        "非转基因不是主要筛选条件。请按证据评分：\n"
        + json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
    )
