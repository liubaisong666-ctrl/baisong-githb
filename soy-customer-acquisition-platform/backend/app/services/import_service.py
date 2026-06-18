from io import BytesIO
import pandas as pd


FIELD_ALIASES = {
    "company_name": ["企业名称", "公司名称", "客户名称", "单位名称", "名称", "company", "company_name"],
    "contact_name": ["联系人", "姓名", "负责人", "contact", "contact_name"],
    "phone": ["电话", "手机号", "手机", "联系电话", "联系方式", "phone", "mobile"],
    "wechat": ["微信", "微信号", "wechat"],
    "email": ["邮箱", "电子邮箱", "email"],
    "province": ["省", "省份", "province"],
    "city": ["市", "城市", "city"],
    "address": ["地址", "详细地址", "address"],
    "website": ["网站", "官网", "网址", "website", "url"],
    "business_scope": ["主营业务", "经营范围", "业务", "行业", "备注", "business", "business_scope"],
    "customer_type": ["客户类型", "类型", "customer_type"],
    "source_url": ["来源网址", "来源URL", "source_url"],
    "raw_text": ["原文", "原始内容", "raw_text"],
}


def _match_column(columns: list[str], aliases: list[str]) -> str | None:
    normalized = {str(column).strip().lower(): column for column in columns}
    for alias in aliases:
        key = alias.strip().lower()
        if key in normalized:
            return normalized[key]
    for column in columns:
        text = str(column).strip().lower()
        if any(alias.strip().lower() in text for alias in aliases):
            return column
    return None


def parse_tabular_bytes(content: bytes, kind: str) -> list[dict]:
    if kind == "excel":
        frame = pd.read_excel(BytesIO(content))
    else:
        try:
            frame = pd.read_csv(BytesIO(content), encoding="utf-8-sig")
        except UnicodeDecodeError:
            frame = pd.read_csv(BytesIO(content), encoding="gbk")
    frame = frame.fillna("")
    columns = list(frame.columns)
    mapping = {field: _match_column(columns, aliases) for field, aliases in FIELD_ALIASES.items()}
    rows: list[dict] = []
    for _, item in frame.iterrows():
        lead: dict = {"lead_source": kind, "status": "new"}
        for field, column in mapping.items():
            if column is not None:
                value = str(item[column]).strip()
                if value and value.lower() != "nan":
                    lead[field] = value
        if not lead.get("company_name"):
            fallback = lead.get("business_scope") or lead.get("contact_name") or lead.get("phone") or "未命名客户"
            lead["company_name"] = str(fallback)[:80]
        rows.append(lead)
    return rows

