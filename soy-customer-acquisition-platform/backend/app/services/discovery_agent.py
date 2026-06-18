import re
import sys
from urllib.parse import urlparse

import requests
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.crypto import decrypt_secret
from app.models import Lead, SystemSetting
from app.schemas import DiscoveryRequest
from app.services.ai_service import score_lead
from app.services.public_web_provider import extract_public_url


SERPAPI_URL = "https://serpapi.com/search.json"
QIANFAN_WEB_SEARCH_URL = "https://qianfan.baidubce.com/v2/ai_search/web_search"


def _mask_key(api_key: str) -> str:
    if not api_key:
        return ""
    return f"{api_key[:6]}...{api_key[-4:]}" if len(api_key) > 12 else "***"


def _redact_url(url: str) -> str:
    return re.sub(r"([?&]api_key=)[^&]+", r"\1***", url)


def _safe_log(message: str) -> None:
    try:
        sys.stdout.buffer.write((message + "\n").encode("utf-8", errors="backslashreplace"))
        sys.stdout.flush()
    except Exception:
        print(message.encode("ascii", errors="backslashreplace").decode("ascii"), flush=True)


BLOCKED_HOST_KEYWORDS = [
    "login",
    "passport",
    "oauth",
    "captcha",
    "accounts.",
    "baike.baidu.com",
    "gips",
    "image.baidu.com",
    "m.baidu.com",
]

TARGET_CUSTOMER_TERMS = [
    "豆腐厂",
    "豆制品厂",
    "腐竹厂",
    "豆浆厂",
    "豆制品",
    "食品加工",
    "植物蛋白",
    "生产加工",
    "工厂",
]

PRODUCT_TERMS = [
    "大豆",
    "豆瓣",
    "脱皮豆瓣",
    "黄豆",
    "豆腐专用",
    "40蛋白",
    "45蛋白",
    "大豆原料",
]

BUYING_TERMS = [
    "采购",
    "求购",
    "询价",
    "原料",
    "供应商",
    "月用量",
    "招标",
    "报价",
]

CONTACT_TERMS = [
    "电话",
    "联系电话",
    "手机",
    "联系方式",
    "地址",
    "联系人",
]

NOISE_TERMS = [
    "招聘",
    "设备",
    "机械",
    "豆腐机",
    "培训",
    "加盟",
    "百科",
    "新闻",
    "资讯",
    "展会",
    "论文",
    "图片",
    "批发价格",
    "多少钱",
    "供应黄页",
    "采购公告",
    "中标",
    "监狱",
    "政府采购",
]


def build_discovery_queries(payload: DiscoveryRequest) -> list[str]:
    queries: list[str] = []
    channel_patterns = [
        "{province} {customer_type} {product} 联系电话",
        "{province} {customer_type} {product} 联系人",
        "{province} {customer_type} {product} 公司",
        "{province} {customer_type} 大豆原料 采购",
        "{province} {customer_type} 豆制品 原料 电话",
        "{province} {customer_type} 食品厂 大豆 采购",
    ]

    for province in payload.provinces[:6]:
        for customer_type in payload.customer_types[:4]:
            product_part = payload.product_keywords[0] if payload.product_keywords else "大豆原料"
            for pattern in channel_patterns:
                queries.append(pattern.format(province=province, customer_type=customer_type, product=product_part))
    return list(dict.fromkeys(queries))[: max(payload.max_results * 3, payload.max_results)]


def _setting(db: Session, key: str, default: str = "", decrypt: bool = False) -> str:
    settings = get_settings()
    item = db.query(SystemSetting).filter(SystemSetting.key == key).first()
    if item:
        if item.is_secret and decrypt:
            value = decrypt_secret(item.value)
        else:
            value = item.value or default
        if key == "search_api_key" and value == settings.effective_ai_api_key:
            return settings.search_api_key or default
        return value

    env_defaults = {
        "search_provider": settings.search_provider,
        "search_api_key": settings.search_api_key,
        "search_api_endpoint": settings.search_api_endpoint,
    }
    return env_defaults.get(key, default)


def _is_allowed_url(url: str) -> bool:
    host = (urlparse(url).hostname or "").lower()
    path = (urlparse(url).path or "").lower()
    if not host or any(keyword in host for keyword in BLOCKED_HOST_KEYWORDS):
        return False
    return not re.search(r"\.(?:jpg|jpeg|png|gif|webp|svg|pdf|zip)(?:$|\?)", path)


def _search_web(db: Session, query: str, limit: int) -> list[str]:
    return [item["url"] for item in _search_web_items(db, query, limit)]


def _search_web_items(db: Session, query: str, limit: int) -> list[dict]:
    provider = _setting(db, "search_provider", get_settings().search_provider).strip().lower() or "qianfan"
    api_key = _setting(db, "search_api_key", decrypt=True)
    if not api_key:
        raise ValueError("搜索引擎API未配置，无法联网找客户。请在接口设置中填写 SEARCH_API_KEY。")
    data = _call_search_api(provider, api_key, query, limit)
    items = _extract_search_items(data)
    return [item for item in items if _is_allowed_url(item["url"])]


def _headers_for(endpoint: str, api_key: str) -> dict[str, str]:
    headers = {
        "Accept": "application/json",
        "Content-Type": "application/json",
        "User-Agent": "SoyMasterAI/1.0",
    }
    if not api_key:
        return headers

    lower = endpoint.lower()
    if "bing.microsoft.com" in lower:
        headers["Ocp-Apim-Subscription-Key"] = api_key
    elif "google.serper.dev" in lower:
        headers["X-API-KEY"] = api_key
    elif "serpapi.com" in lower:
        pass
    elif "tavily" in lower:
        pass
    else:
        headers.update(
            {
                "Authorization": f"Bearer {api_key}",
                "X-API-Key": api_key,
                "api-key": api_key,
            }
        )
    return headers


def _json_or_raise(response: requests.Response, provider: str = "") -> dict | list:
    if not response.ok:
        _safe_log(
            f"[SearchAPI:{provider or 'unknown'}] status={response.status_code} url={_redact_url(response.url)} raw={response.text[:2000]}",
        )
        response.raise_for_status()
    content_type = response.headers.get("content-type", "").lower()
    if "json" not in content_type and not response.text.strip().startswith(("{", "[")):
        _safe_log(
            f"[SearchAPI:{provider or 'unknown'}] non-json status={response.status_code} url={_redact_url(response.url)} raw={response.text[:2000]}",
        )
        raise ValueError("搜索中转站不兼容：返回的不是JSON。")
    try:
        return response.json()
    except ValueError as exc:
        _safe_log(
            f"[SearchAPI:{provider or 'unknown'}] json-parse-error status={response.status_code} url={_redact_url(response.url)} raw={response.text[:2000]}",
        )
        raise ValueError("搜索中转站不兼容：返回的不是JSON。") from exc


def serpapi_raw_search(api_key: str, query: str = "soybean importer usa", limit: int = 10) -> dict | list:
    count = max(1, min(limit, 10))
    params = {
        "q": query,
        "engine": "google",
        "api_key": api_key,
        "num": count,
    }
    _safe_log(
        f"[SerpAPI] SEARCH_API_KEY loaded len={len(api_key or '')} masked={_mask_key(api_key)} endpoint={SERPAPI_URL} engine=google q={query!r}",
    )
    response = requests.get(SERPAPI_URL, params=params, timeout=20)
    redacted_url = response.url.replace(api_key, _mask_key(api_key)) if api_key else response.url
    _safe_log(
        f"[SerpAPI] response status={response.status_code} url={redacted_url} raw={response.text[:2000]}",
    )
    return _json_or_raise(response, "serpapi")


def _qianfan_query_text(query: str) -> str:
    text = " ".join(query.split())
    score = 0
    chars: list[str] = []
    for char in text:
        score += 1 if char.isascii() else 2
        if score > 72:
            break
        chars.append(char)
    return "".join(chars) or "豆腐厂 大豆豆瓣 采购 联系电话"


def qianfan_raw_search(api_key: str, query: str, limit: int = 10) -> dict | list:
    count = max(1, min(limit, 10))
    headers = {
        "Accept": "application/json",
        "Content-Type": "application/json",
        "Authorization": f"Bearer {api_key}",
        "X-Appbuilder-Authorization": f"Bearer {api_key}",
    }
    payload = {
        "messages": [{"role": "user", "content": _qianfan_query_text(query)}],
        "search_source": "baidu_search_v2",
        "resource_type_filter": [{"type": "web", "top_k": count}],
    }
    _safe_log(
        f"[QianfanSearch] SEARCH_API_KEY loaded len={len(api_key or '')} masked={_mask_key(api_key)} endpoint={QIANFAN_WEB_SEARCH_URL} q={payload['messages'][0]['content']!r}",
    )
    response = requests.post(QIANFAN_WEB_SEARCH_URL, headers=headers, json=payload, timeout=20)
    _safe_log(
        f"[QianfanSearch] response status={response.status_code} url={_redact_url(response.url)} raw={response.text[:2000]}",
    )
    return _json_or_raise(response, "qianfan")


def _call_search_api(provider: str, api_key: str, query: str, limit: int) -> dict | list:
    provider = provider.strip().lower() or "qianfan"
    count = max(1, min(limit, 10))

    if provider == "serpapi":
        return serpapi_raw_search(api_key=api_key, query=query, limit=count)

    if provider in {"qianfan", "baidu_qianfan", "baidu"}:
        return qianfan_raw_search(api_key=api_key, query=query, limit=count)

    if provider == "tavily":
        response = requests.post(
            "https://api.tavily.com/search",
            headers=_headers_for("https://api.tavily.com/search", api_key),
            json={"api_key": api_key, "query": query, "max_results": count},
            timeout=12,
        )
        return _json_or_raise(response, provider)

    if provider == "bing":
        endpoint = "https://api.bing.microsoft.com/v7.0/search"
        response = requests.get(endpoint, params={"q": query, "count": count, "mkt": "zh-CN"}, headers=_headers_for(endpoint, api_key), timeout=12)
        return _json_or_raise(response, provider)

    if provider == "brave":
        response = requests.get(
            "https://api.search.brave.com/res/v1/web/search",
            params={"q": query, "count": count},
            headers={"Accept": "application/json", "X-Subscription-Token": api_key},
            timeout=12,
        )
        return _json_or_raise(response, provider)

    if provider == "exa":
        response = requests.post(
            "https://api.exa.ai/search",
            headers={"Accept": "application/json", "Content-Type": "application/json", "x-api-key": api_key},
            json={"query": query, "numResults": count},
            timeout=12,
        )
        return _json_or_raise(response, provider)

    raise ValueError(f"暂不支持的搜索服务商：{provider}")


def _extract_urls(data: dict | list) -> list[str]:
    urls: list[str] = []

    def walk(value):
        if isinstance(value, dict):
            for key in ("url", "link", "href", "source_url"):
                found = value.get(key)
                if isinstance(found, str) and found.startswith(("http://", "https://")):
                    urls.append(found)
            for key in ("organic_results", "local_results", "places_results", "references"):
                child = value.get(key)
                if isinstance(child, list):
                    walk(child)
            for child in value.values():
                walk(child)
        elif isinstance(value, list):
            for item in value:
                walk(item)

    walk(data)
    return list(dict.fromkeys(urls))


def _first_text(value: dict, keys: tuple[str, ...]) -> str:
    for key in keys:
        found = value.get(key)
        if isinstance(found, str) and found.strip():
            return found.strip()
    return ""


def _extract_search_items(data: dict | list) -> list[dict]:
    items: list[dict] = []
    seen: set[str] = set()

    def add_item(value: dict) -> None:
        url = _first_text(value, ("url", "link", "href", "source_url"))
        if not url.startswith(("http://", "https://")) or url in seen:
            return
        seen.add(url)
        title = _first_text(value, ("title", "name", "company_name", "website"))
        snippets = [
            _first_text(value, ("snippet",)),
            _first_text(value, ("content",)),
            _first_text(value, ("markdown_text",)),
        ]
        items.append(
            {
                "url": url,
                "title": title,
                "snippet": " ".join(part for part in snippets if part).strip(),
                "source": _first_text(value, ("website", "source", "displayed_link")),
            }
        )

    def walk(value):
        if isinstance(value, dict):
            add_item(value)
            for child in value.values():
                walk(child)
        elif isinstance(value, list):
            for item in value:
                walk(item)

    walk(data)
    return items


def _short_text(value: str, limit: int = 700) -> str:
    text = re.sub(r"\s+", " ", value or "").strip()
    return text[:limit]


def _domain_name(url: str) -> str:
    return (urlparse(url).hostname or url).removeprefix("www.")


def _keyword_hits(text: str, keywords: list[str]) -> list[str]:
    return [keyword for keyword in keywords if keyword in text]


def _search_item_precision(item: dict) -> tuple[int, list[str]]:
    url = item.get("url") or ""
    host = _domain_name(url).lower()
    text = " ".join([item.get("title") or "", item.get("snippet") or "", host])
    target_hits = _keyword_hits(text, TARGET_CUSTOMER_TERMS)
    product_hits = _keyword_hits(text, PRODUCT_TERMS)
    buying_hits = _keyword_hits(text, BUYING_TERMS)
    contact_hits = _keyword_hits(text, CONTACT_TERMS)
    noise_hits = _keyword_hits(text, NOISE_TERMS)

    score = 0
    score += min(len(target_hits) * 3, 12)
    score += min(len(product_hits) * 2, 8)
    score += min(len(buying_hits) * 2, 8)
    score += min(len(contact_hits) * 2, 6)
    if re.search(r"(公司|工厂|食品厂|豆业|豆制品|腐竹|豆腐)", text):
        score += 4
    if re.search(r"(1[3-9]\d{9}|0\d{2,3}[-\s]?\d{7,8})", text):
        score += 5
    if "com" in host or "cn" in host:
        score += 1
    score -= min(len(noise_hits) * 4, 20)
    if any(domain in host for domain in ["baike", "gov.cn", "mofcom.gov.cn", "jmtv.com.cn"]):
        score -= 12
    if any(term in text for term in ["设备", "机械", "豆腐机"]) and not buying_hits:
        score -= 12
    if any(term in text for term in ["批发", "厂家批发", "供应", "价格"]) and not target_hits:
        score -= 8

    reasons = []
    if target_hits:
        reasons.append("客户类型:" + "、".join(target_hits[:4]))
    if product_hits:
        reasons.append("产品相关:" + "、".join(product_hits[:4]))
    if buying_hits:
        reasons.append("采购信号:" + "、".join(buying_hits[:4]))
    if contact_hits:
        reasons.append("联系方式:" + "、".join(contact_hits[:4]))
    if noise_hits:
        reasons.append("噪声:" + "、".join(noise_hits[:4]))
    reasons.append(f"精准分:{score}")
    return score, reasons


def _is_precise_search_item(item: dict) -> tuple[bool, str]:
    score, reasons = _search_item_precision(item)
    text = " ".join([item.get("title") or "", item.get("snippet") or "", _domain_name(item.get("url") or "")])
    has_customer = bool(_keyword_hits(text, TARGET_CUSTOMER_TERMS))
    has_product = bool(_keyword_hits(text, PRODUCT_TERMS))
    has_contact_or_buying = bool(_keyword_hits(text, CONTACT_TERMS) or _keyword_hits(text, BUYING_TERMS))
    if score >= 10 and has_customer and has_product and has_contact_or_buying:
        return True, "；".join(reasons)
    return False, "过滤低精准结果：" + "；".join(reasons)


def _lead_data_from_search_item(item: dict) -> dict:
    url = item.get("url") or ""
    title = _short_text(item.get("title") or "", 255)
    text = _short_text(" ".join([item.get("title") or "", item.get("snippet") or ""]), 6000)
    phones = sorted(set(re.findall(r"(?:\+?86[-\s]?)?(?:1[3-9]\d{9}|0\d{2,3}[-\s]?\d{7,8})", text)))
    emails = sorted(set(re.findall(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", text)))
    address_match = re.search(r"地址[:：]?\s?(.{6,120}?)(?:电话|邮箱|E-mail|邮编|$)", text, re.IGNORECASE)
    matched_keywords = [
        keyword
        for keyword in TARGET_CUSTOMER_TERMS + PRODUCT_TERMS + BUYING_TERMS
        if keyword in text
    ]
    company_name = title or _domain_name(url)
    company_name = re.split(r"[-_|—]", company_name, maxsplit=1)[0].strip() or _domain_name(url)
    has_contact = bool(phones or emails)
    return {
        "company_name": company_name[:255],
        "phone": phones[0] if phones else None,
        "email": emails[0] if emails else None,
        "address": address_match.group(1).strip() if address_match else None,
        "website": f"{urlparse(url).scheme}://{urlparse(url).netloc}" if urlparse(url).netloc else None,
        "business_scope": "、".join(matched_keywords) if matched_keywords else _short_text(item.get("snippet") or title, 500),
        "lead_source": "public_search",
        "source_url": url,
        "raw_text": text,
        "status": "new" if has_contact else "pending_contact",
    }


def test_search_api_connection(provider: str, api_key: str, query: str, limit: int = 3) -> dict:
    data = _call_search_api(provider, api_key, query, limit)
    urls = [url for url in _extract_urls(data) if _is_allowed_url(url)]
    if not urls:
        raise ValueError("接口已返回JSON，但没有解析到URL。请确认这是搜索接口，不是AI聊天接口。")
    return {
        "ok": True,
        "query": query,
        "provider": provider,
        "urls": urls[:limit],
        "url_count": len(urls),
        "source": provider,
    }


def _search_error_message(exc: Exception) -> str:
    response = getattr(exc, "response", None)
    status_code = getattr(response, "status_code", None)
    if status_code in {401, 403}:
        return "搜索API Key 无效、没权限或额度不可用。请在接口设置里填写百度千帆 API Key；也可以先手动粘贴公开网页URL。"
    if status_code == 429:
        return "搜索API 调用太频繁或额度用完。请稍后重试，或先手动粘贴公开网页URL。"
    if status_code:
        return f"搜索API 返回 {status_code}，本次已跳过自动搜索。请检查搜索API地址和Key。"

    lower = str(exc).lower()
    if "timeout" in lower:
        return "连接搜索API超时，本次已跳过自动搜索。请稍后重试，或先手动粘贴公开网页URL。"
    if "不是json" in str(exc) or "不兼容" in str(exc):
        return "搜索中转站不兼容：接口没有返回可解析的 JSON 搜索结果。请检查搜索API地址是否是搜索接口，不是AI聊天接口。"
    return "搜索API 调用失败，本次已跳过自动搜索。请检查搜索API Key、地址和网络。"


def _lead_exists(db: Session, data: dict) -> bool:
    source_url = data.get("source_url")
    phone = data.get("phone")
    email = data.get("email")
    raw_text = data.get("raw_text")
    query = db.query(Lead)
    clauses = []
    if source_url:
        clauses.append(Lead.source_url == source_url)
    if phone:
        clauses.append(Lead.phone == phone)
    if email:
        clauses.append(Lead.email == email)
    if raw_text:
        clauses.append(Lead.raw_text == raw_text)
    if not clauses:
        return False
    return query.filter(or_(*clauses)).first() is not None


def _extract_social_comment_leads(db: Session, text: str | None, auto_score: bool) -> tuple[list[Lead], list[dict], list[dict]]:
    if not text:
        return [], [], []

    created: list[Lead] = []
    errors: list[dict] = []
    existing_items: list[dict] = []
    lines = [line.strip() for line in re.split(r"[\n\r]+", text) if line.strip()]
    soy_terms = [
        "大豆",
        "豆瓣",
        "豆腐",
        "腐竹",
        "豆制品",
        "豆浆",
        "蛋白",
        "原料",
        "采购",
        "求购",
        "报价",
        "厂家",
        "工厂",
    ]

    for index, line in enumerate(lines[:120], start=1):
        if not any(term in line for term in soy_terms):
            continue
        phones = re.findall(r"(?:\+?86[-\s]?)?(?:1[3-9]\d{9}|0\d{2,3}[-\s]?\d{7,8})", line)
        emails = re.findall(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", line)
        wechat_match = re.search(r"(?:微信|vx|VX|v信|微.?信)[：:\s-]*([A-Za-z][A-Za-z0-9_-]{5,19})", line)
        company_match = re.search(r"([\u4e00-\u9fa5A-Za-z0-9（）()]{2,40}(?:公司|工厂|食品厂|豆腐厂|豆制品厂|腐竹厂))", line)
        company_name = company_match.group(1) if company_match else f"社媒评论线索{index}"

        matched_terms = [term for term in soy_terms if term in line][:6]
        has_contact = bool(phones or emails or wechat_match)
        data = {
            "company_name": company_name[:255],
            "phone": phones[0] if phones else None,
            "email": emails[0] if emails else None,
            "wechat": wechat_match.group(1) if wechat_match else None,
            "business_scope": "社媒评论提到：" + "、".join(matched_terms),
            "lead_source": "social_comment",
            "source_url": None,
            "raw_text": line[:6000],
            "status": "new" if has_contact else "pending_contact",
        }
        if _lead_exists(db, data):
            existing_items.append({"url": f"社媒评论第{index}行", "message": "已在客户库，跳过"})
            continue

        try:
            lead = Lead(**data)
            db.add(lead)
            db.commit()
            db.refresh(lead)
            if auto_score:
                try:
                    lead = score_lead(db, lead)
                except Exception as exc:
                    errors.append({"url": f"社媒评论第{index}行", "message": f"已保存，但AI评分失败：{exc}"})
            created.append(lead)
        except Exception as exc:
            db.rollback()
            errors.append({"url": f"社媒评论第{index}行", "message": str(exc)})

    return created, errors, existing_items


def _create_lead_from_data(db: Session, data: dict, auto_score: bool, url_label: str, errors: list[dict], existing_items: list[dict]) -> Lead | None:
    if _lead_exists(db, data):
        existing_items.append({"url": url_label, "message": "已在客户库，跳过"})
        return None

    try:
        lead = Lead(**data)
        db.add(lead)
        db.commit()
        db.refresh(lead)
    except Exception as exc:
        db.rollback()
        errors.append({"url": url_label, "message": str(exc)})
        return None

    if auto_score:
        try:
            lead = score_lead(db, lead)
        except Exception as exc:
            db.rollback()
            try:
                db.refresh(lead)
            except Exception:
                pass
            errors.append({"url": url_label, "message": f"已保存，但AI评分失败：{exc}"})
    return lead


def discover_public_leads(db: Session, payload: DiscoveryRequest) -> dict:
    queries = build_discovery_queries(payload)
    seed_urls: list[str] = [str(url) for url in payload.seed_urls if _is_allowed_url(str(url))]
    candidate_urls: list[str] = list(seed_urls)
    search_items: list[dict] = []
    seen_urls: set[str] = set(candidate_urls)
    used_search_api = False
    zero_result_queries: list[str] = []
    errors: list[dict] = []
    existing_items: list[dict] = []
    filtered_items: list[dict] = []
    queries_without_new = 0
    configured_provider = _setting(db, "search_provider", get_settings().search_provider).strip().lower() or "qianfan"
    configured_key = _setting(db, "search_api_key", decrypt=True)
    has_configured_search_api = bool(configured_key)

    if not has_configured_search_api:
        errors.append({"url": "搜索API", "message": "搜索引擎API未配置，无法联网找客户。请在接口设置中配置百度千帆的 SEARCH_API_KEY。"})
    else:
        for query in queries:
            if len(search_items) + len(seed_urls) >= payload.max_results:
                break
            try:
                items = _search_web_items(db, query, payload.max_results)
            except Exception as exc:
                errors.append({"url": "搜索API", "message": _search_error_message(exc)})
                break
            used_search_api = True
            if not items:
                zero_result_queries.append(query)
            new_in_query = 0
            for item in items:
                url = item["url"]
                if url in seen_urls:
                    continue
                seen_urls.add(url)
                is_precise, precision_reason = _is_precise_search_item(item)
                if not is_precise:
                    filtered_items.append({"url": url, "message": precision_reason})
                    continue
                data = _lead_data_from_search_item(item)
                if _lead_exists(db, data):
                    existing_items.append({"url": url, "message": "已在客户库，跳过"})
                    continue
                candidate_urls.append(url)
                search_items.append(item)
                new_in_query += 1
                if len(search_items) + len(seed_urls) >= payload.max_results:
                    break
            queries_without_new = 0 if new_in_query else queries_without_new + 1
            if queries_without_new >= 4 and (existing_items or zero_result_queries):
                break

    candidate_urls = candidate_urls[: payload.max_results]
    created, social_errors, social_existing = _extract_social_comment_leads(db, payload.social_comments, payload.auto_score)
    errors.extend(social_errors)
    existing_items.extend(social_existing)

    for item in search_items[: payload.max_results]:
        data = _lead_data_from_search_item(item)
        lead = _create_lead_from_data(db, data, payload.auto_score, item["url"], errors, existing_items)
        if lead:
            created.append(lead)

    for url in seed_urls[: payload.max_results]:
        try:
            data = extract_public_url(url)
            data["lead_source"] = "public_search"
        except Exception as exc:
            errors.append({"url": url, "message": str(exc)})
            continue
        lead = _create_lead_from_data(db, data, payload.auto_score, url, errors, existing_items)
        if lead:
            created.append(lead)

    has_search_error = any(item.get("url") == "搜索API" for item in errors)
    missing_search_api = any("搜索引擎API未配置" in item.get("message", "") for item in errors)
    existing_count = len(existing_items)
    failure_count = len(errors)
    filtered_count = len(filtered_items)
    if created:
        message = f"已完成精准线索发现：新增 {len(created)} 条，已在库 {existing_count} 条，已过滤 {filtered_count} 条低精准结果。"
    elif existing_count:
        message = f"搜索正常，本轮结果已有 {existing_count} 条在客户库中，另过滤 {filtered_count} 条低精准结果。"
    elif filtered_count:
        message = f"搜索正常，但本轮 {filtered_count} 条结果未达到精准客户标准，没有入库。"
    elif candidate_urls:
        message = "搜索正常，但本轮候选未能新增客户。"
    elif missing_search_api:
        message = "搜索引擎API未配置，无法联网找客户。请先在接口设置中配置百度千帆。"
    elif has_search_error:
        message = "搜索API不可用，已跳过自动搜索。请更换搜索API Key/地址，或先粘贴公开网页URL。"
    else:
        message = "未配置搜索API时，请先粘贴公开网页URL或公开评论文本，或在接口设置中配置搜索 API Key。"

    return {
        "queries": queries,
        "candidate_urls": candidate_urls,
        "created": created,
        "created_count": len(created),
        "errors": errors,
        "existing_items": existing_items,
        "existing_count": existing_count,
        "filtered_items": filtered_items,
        "filtered_count": filtered_count,
        "failure_count": failure_count,
        "used_search_api": used_search_api,
        "search_provider": configured_provider,
        "zero_result_queries": zero_result_queries,
        "message": message,
    }
