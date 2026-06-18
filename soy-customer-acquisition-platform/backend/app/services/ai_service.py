import json
import re
from fastapi import HTTPException
from openai import OpenAI
from sqlalchemy.orm import Session
from app.core.config import get_settings
from app.core.crypto import decrypt_secret
from app.models import AiLog, AiScript, Lead, SystemSetting
from app.services.lead_scoring_agent import SCORING_SYSTEM_PROMPT, build_scoring_prompt
from app.services.sales_script_agent import SCRIPT_SYSTEM_PROMPT, build_script_prompt


def _setting(db: Session, key: str, default: str = "", decrypt: bool = False) -> str:
    item = db.query(SystemSetting).filter(SystemSetting.key == key).first()
    if not item:
        return default
    if item.is_secret and decrypt:
        return decrypt_secret(item.value)
    return item.value or default


def _client_and_settings(db: Session) -> tuple[OpenAI, dict[str, str]]:
    app_settings = get_settings()
    api_key = app_settings.effective_ai_api_key
    if not api_key:
        raise HTTPException(status_code=400, detail="AI模型API未配置，无法分析客户。请先在接口设置里填写 AI_API_KEY。")
    settings = {
        "openai_base_url": app_settings.effective_ai_base_url,
        "openai_model": app_settings.effective_ai_model_name,
        "openai_max_tokens": _setting(db, "openai_max_tokens", "1200"),
        "company_intro": _setting(db, "company_intro"),
        "product_intro": _setting(db, "product_intro"),
        "sales_name": _setting(db, "sales_name"),
        "sales_phone": _setting(db, "sales_phone"),
        "shipping_region": _setting(db, "shipping_region"),
        "product_points": _setting(db, "product_points"),
    }
    return OpenAI(api_key=api_key, base_url=settings["openai_base_url"], timeout=45), settings


def _has_ai_key() -> bool:
    return bool(get_settings().effective_ai_api_key)


def _log(db: Session, agent_name: str, lead_id: int | None, prompt: str, response: str | None, success: bool, error: str | None, tokens: int | None):
    db.add(
        AiLog(
            agent_name=agent_name,
            lead_id=lead_id,
            prompt=prompt,
            response=response,
            tokens_used=tokens,
            success=success,
            error_message=error,
        )
    )


def _json_from_text(text: str) -> dict:
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        match = re.search(r"\{.*\}", text, flags=re.S)
        if not match:
            raise
        return json.loads(match.group(0))


def _chat_completion_with_fallback(client: OpenAI, settings: dict[str, str], messages: list[dict[str, str]]):
    token_limit = int(settings.get("openai_max_tokens") or "1200")
    attempts = [
        {
            "name": "json_object",
            "kwargs": {
                "model": settings["openai_model"],
                "messages": messages,
                "temperature": 0.2,
                "max_tokens": token_limit,
                "response_format": {"type": "json_object"},
            },
        },
        {
            "name": "plain_chat",
            "kwargs": {
                "model": settings["openai_model"],
                "messages": messages,
                "temperature": 0.2,
                "max_tokens": token_limit,
            },
        },
        {
            "name": "minimal",
            "kwargs": {
                "model": settings["openai_model"],
                "messages": messages,
            },
        },
    ]
    errors: list[str] = []
    for attempt in attempts:
        try:
            return client.chat.completions.create(**attempt["kwargs"])
        except Exception as exc:
            errors.append(f"{attempt['name']}: {exc}")
            lower = str(exc).lower()
            if attempt["name"] == "json_object" and any(marker in lower for marker in ["response_format", "json", "unsupported", "not supported"]):
                continue
            if attempt["name"] == "plain_chat" and any(marker in lower for marker in ["max_tokens", "temperature", "unsupported", "not supported"]):
                continue
            if any(marker in lower for marker in ["connection", "connect", "timeout", "temporarily", "rate limit", "429"]):
                continue
            if attempt["name"] == "minimal":
                break
            raise
    raise RuntimeError("; ".join(errors[-3:]))


def _chat_json(db: Session, agent_name: str, lead: Lead | None, system_prompt: str, user_prompt: str) -> dict:
    client, settings = _client_and_settings(db)
    response_text = None
    try:
        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ]
        response = _chat_completion_with_fallback(client, settings, messages)
        response_text = response.choices[0].message.content or "{}"
        data = _json_from_text(response_text)
        tokens = response.usage.total_tokens if response.usage else None
        _log(db, agent_name, lead.id if lead else None, user_prompt, response_text, True, None, tokens)
        return data
    except Exception as exc:
        _log(db, agent_name, lead.id if lead else None, user_prompt, response_text, False, str(exc), None)
        raise HTTPException(status_code=502, detail=f"AI调用失败：{exc}") from exc


def _tier(score: int) -> str:
    if score >= 90:
        return "S"
    if score >= 80:
        return "A"
    if score >= 65:
        return "B"
    if score >= 50:
        return "C"
    return "D"


def _local_score_data(lead: Lead) -> dict:
    text = " ".join(
        [
            lead.company_name or "",
            lead.customer_type or "",
            lead.business_scope or "",
            lead.raw_text or "",
            lead.province or "",
            lead.city or "",
        ]
    )
    high_value_keywords = ["豆腐厂", "豆制品厂", "腐竹", "豆皮", "支竹", "豆浆", "豆腐花", "千叶豆腐", "豆制品", "食品加工"]
    product_keywords = ["大豆", "豆瓣", "脱皮豆瓣", "豆腐专用", "40蛋白", "45蛋白", "大豆原料", "豆粉", "豆奶粉", "大豆分离蛋白"]
    buying_signals = ["采购", "求购", "招标", "询价", "报价", "原料", "供应商", "月用量", "联系方式", "联系电话"]
    negative_signals = ["招聘", "设备", "机械", "培训", "加盟", "资讯", "新闻", "展会", "论文", "百科"]
    authenticity_fields = [lead.company_name, lead.phone, lead.email, lead.address, lead.website, lead.source_url]
    contact_fields = [lead.phone, lead.email, lead.wechat, lead.address]
    valuable_regions = ["山东", "河南", "河北", "江苏", "浙江", "广东", "四川", "辽宁", "吉林", "黑龙江", "江西", "广西"]

    score = 35
    matched_customer = [keyword for keyword in high_value_keywords if keyword in text]
    matched_product = [keyword for keyword in product_keywords if keyword in text]
    matched_buying = [keyword for keyword in buying_signals if keyword in text]
    matched_negative = [keyword for keyword in negative_signals if keyword in text]
    score += min(len(matched_customer) * 10, 30)
    score += min(len(matched_product) * 7, 25)
    score += min(len(matched_buying) * 6, 18)
    score += sum(1 for value in contact_fields if value) * 4
    score += sum(1 for value in authenticity_fields if value) * 3
    if any(region in text for region in valuable_regions):
        score += 6
    if "贸易" in text and not matched_customer:
        score -= 8
    if matched_negative and not matched_buying:
        score -= min(len(matched_negative) * 5, 15)
    if lead.phone or lead.wechat:
        score += 5
    score = max(0, min(100, score))

    contact_completeness = "high" if sum(1 for value in contact_fields if value) >= 3 else "medium" if sum(1 for value in contact_fields if value) >= 1 else "low"
    company_authenticity = "high" if sum(1 for value in authenticity_fields if value) >= 4 else "medium" if sum(1 for value in authenticity_fields if value) >= 2 else "low"
    purchase_probability = "high" if score >= 80 else "medium" if score >= 60 else "low"
    industry_match = bool(matched_customer and matched_product) or bool(matched_product and matched_buying)
    reason = (
        f"本地规则评级：匹配到{('、'.join((matched_customer + matched_product + matched_buying)[:10]) or '少量相关词')}。"
        f"联系方式完整度为{contact_completeness}，企业真实性为{company_authenticity}。"
        "重点判断是否可能采购大豆、豆瓣、脱皮豆瓣或40-45蛋白豆瓣。"
    )
    if purchase_probability == "high":
        recommended_next_action = "优先电话或微信跟进，确认月用量、蛋白要求、到货地区，并询问是否方便寄样或发产品指标。"
    elif purchase_probability == "medium":
        recommended_next_action = "先用低压力话术确认是否负责原料采购，再询问目前主要用大豆、豆瓣还是脱皮豆瓣。"
    else:
        recommended_next_action = "先核实是否为生产/采购主体；若只是资讯、设备或目录页，暂缓主动开发。"
    return {
        "score": score,
        "tier": _tier(score),
        "industry_match": industry_match,
        "purchase_probability": purchase_probability,
        "company_authenticity": company_authenticity,
        "contact_completeness": contact_completeness,
        "reason": reason,
        "recommended_next_action": recommended_next_action,
    }


def _apply_score_data(db: Session, lead: Lead, data: dict) -> Lead:
    lead.score = int(data.get("score", 0))
    lead.tier = str(data.get("tier", "D")).upper()[:1]
    lead.industry_match = bool(data.get("industry_match", False))
    lead.purchase_probability = str(data.get("purchase_probability", "low"))
    lead.company_authenticity = str(data.get("company_authenticity", "low"))
    lead.contact_completeness = str(data.get("contact_completeness", "low"))
    lead.ai_reason = str(data.get("reason", ""))
    lead.recommended_next_action = str(data.get("recommended_next_action", ""))
    db.commit()
    db.refresh(lead)
    return lead


def score_lead(db: Session, lead: Lead) -> Lead:
    if not _has_ai_key():
        data = _local_score_data(lead)
        _log(
            db,
            "Lead Scoring Agent",
            lead.id,
            "AI模型API未配置，使用本地规则评分。",
            json.dumps(data, ensure_ascii=False),
            True,
            None,
            0,
        )
        return _apply_score_data(db, lead, data)

    prompt = build_scoring_prompt(lead)
    data = _chat_json(db, "Lead Scoring Agent", lead, SCORING_SYSTEM_PROMPT, prompt)
    return _apply_score_data(db, lead, data)


def generate_sales_script(db: Session, lead: Lead, scenario: str) -> AiScript:
    if not _has_ai_key():
        opening = f"{lead.contact_name or '老板'}您好，我这边长期供应大豆豆瓣、脱皮豆瓣、豆腐专用豆瓣和40-45蛋白豆瓣。"
        need = "想了解一下贵厂近期有没有豆制品原料采购计划，对蛋白、规格和到货地区有没有要求？"
        script = AiScript(
            lead_id=lead.id,
            scenario=scenario,
            wechat_script=f"{opening}{need} 如果方便，我可以先按您的用量和指标给您整理一份报价，也可以先寄样品看看。",
            phone_script=f"您好，请问是{lead.company_name}吗？我这边做大豆豆瓣、脱皮豆瓣和40-45蛋白豆瓣供应，想跟您确认一下近期是否有豆腐、腐竹或豆制品原料采购需求。",
            sms_script=f"{lead.contact_name or '老板'}您好，我们供应大豆豆瓣/脱皮豆瓣/40-45蛋白豆瓣，可按需求报价和寄样。方便时可联系我确认规格和用量。",
            email_subject=f"{lead.company_name}豆制品原料采购沟通",
            email_body=f"{lead.contact_name or '负责人'}您好：\n\n我们长期供应大豆豆瓣、脱皮豆瓣、豆腐专用豆瓣、40-45蛋白豆瓣，适合豆腐厂、豆制品厂、腐竹厂等原料使用。\n\n如果贵司近期有采购计划，可告知月用量、蛋白要求、到货地区和规格要求，我这边再按实际需求报价，也可先安排样品沟通。\n\n谢谢。",
            follow_up_script="上次和您沟通过豆制品原料需求，想再确认一下近期是否需要看样品或报价？我可以按您的蛋白指标和到货地区整理方案。",
        )
        db.add(script)
        _log(db, "Sales Script Agent", lead.id, "AI模型API未配置，使用本地模板生成话术。", "local_template", True, None, 0)
        db.commit()
        db.refresh(script)
        return script

    _, settings = _client_and_settings(db)
    prompt = build_script_prompt(lead, scenario, settings)
    data = _chat_json(db, "Sales Script Agent", lead, SCRIPT_SYSTEM_PROMPT, prompt)
    script = AiScript(
        lead_id=lead.id,
        scenario=scenario,
        wechat_script=data.get("wechat_script", ""),
        phone_script=data.get("phone_script", ""),
        sms_script=data.get("sms_script", ""),
        email_subject=data.get("email_subject", ""),
        email_body=data.get("email_body", ""),
        follow_up_script=data.get("follow_up_script", ""),
    )
    db.add(script)
    db.commit()
    db.refresh(script)
    return script


def _local_wechat_prepare_data(lead: Lead) -> dict:
    boss = lead.contact_name or "老板"
    company = lead.company_name
    region = " ".join([lead.province or "", lead.city or ""]).strip()
    product_line = "40-45蛋白豆瓣、脱皮豆瓣、豆腐专用豆瓣和大豆原料"
    need_question = "想了解下贵厂近期是否有豆制品原料采购需求，月用量、蛋白要求和到货地区大概是什么情况"
    add_friend_note = f"{boss}您好，我做{product_line}，想了解贵厂原料采购需求。"
    if len(add_friend_note) > 48:
        add_friend_note = f"{boss}您好，我做40-45蛋白豆瓣和大豆原料，想了解贵厂采购需求。"
    return {
        "add_friend_note": add_friend_note,
        "first_message": (
            f"{boss}您好，我是做大豆豆瓣和豆制品原料供应的，主要有{product_line}。"
            f"看到贵公司{company}{'在' + region if region else ''}，想问下{need_question}？"
        ),
        "phone_to_wechat_script": (
            f"您好，请问是{company}负责原料采购的老板吗？我这边主要供应{product_line}。"
            "电话里不多打扰，方便的话我加您微信，把产品指标和样品信息发您，您有需要时直接看就行。"
        ),
        "second_follow_up": (
            f"{boss}您好，昨天和您沟通过豆瓣/大豆原料的事。"
            "我这边可以按您实际用量、蛋白指标和到货地区再整理报价；如果暂时不采购，也可以先留个联系方式后面有需求再对接。"
        ),
        "intent_question": "您这边目前主要用大豆、豆瓣还是脱皮豆瓣？月用量大概多少吨，对蛋白和水分有没有固定要求？",
        "compliance_note": "请人工判断后再添加微信，不做批量自动加好友，不发送骚扰信息。",
    }


def generate_wechat_prepare(db: Session, lead: Lead) -> dict:
    local_data = _local_wechat_prepare_data(lead)
    if not _has_ai_key():
        _log(
            db,
            "Wechat Follow-up Agent",
            lead.id,
            "AI模型API未配置，使用本地微信沟通模板。",
            json.dumps(local_data, ensure_ascii=False),
            True,
            None,
            0,
        )
        db.commit()
        return local_data

    system_prompt = (
        "你是中国大豆、豆瓣、豆制品原料行业的B2B销售专家。"
        "请为销售人员生成适合人工加微信沟通的简短话术。"
        "不能自动加微信，不能骚扰客户，不能夸大承诺，不能虚构价格、库存或发货时间。"
        "产品重点是大豆豆瓣、脱皮豆瓣、豆腐专用豆瓣、40-45蛋白豆瓣、大豆原料。"
        "只返回JSON。"
    )
    user_prompt = f"""
客户信息：
公司：{lead.company_name}
联系人：{lead.contact_name or ""}
电话：{lead.phone or ""}
微信：{lead.wechat or ""}
地区：{lead.province or ""} {lead.city or ""}
主营业务：{lead.business_scope or ""}
客户等级：{lead.tier or "未评级"}
评分原因：{lead.ai_reason or ""}

请返回严格JSON：
{{
  "add_friend_note": "加微信好友备注，尽量48字以内",
  "first_message": "微信通过后的第一句话，自然简短",
  "phone_to_wechat_script": "没有微信时，电话里请求加微信的话术",
  "second_follow_up": "微信二次跟进话术",
  "intent_question": "用于确认采购意向的关键问题",
  "compliance_note": "合规提醒"
}}
"""
    data = _chat_json(db, "Wechat Follow-up Agent", lead, system_prompt, user_prompt)
    merged = {**local_data, **{key: value for key, value in data.items() if value}}
    return merged
