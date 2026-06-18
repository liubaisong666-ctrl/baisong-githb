import re
import socket
from urllib.parse import urlparse
import requests
from bs4 import BeautifulSoup


SOY_KEYWORDS = ["大豆", "豆瓣", "豆腐", "豆制品", "腐竹", "豆浆", "植物蛋白", "食品加工", "非转基因"]


def _is_public_host(hostname: str) -> bool:
    if hostname in {"localhost", "127.0.0.1", "::1"}:
        return False
    try:
        ip = socket.gethostbyname(hostname)
    except socket.gaierror:
        return True
    return not (
        ip.startswith("10.")
        or ip.startswith("127.")
        or ip.startswith("192.168.")
        or ip.startswith("172.16.")
        or ip.startswith("172.17.")
        or ip.startswith("172.18.")
        or ip.startswith("172.19.")
        or ip.startswith("172.20.")
        or ip.startswith("172.21.")
        or ip.startswith("172.22.")
        or ip.startswith("172.23.")
        or ip.startswith("172.24.")
        or ip.startswith("172.25.")
        or ip.startswith("172.26.")
        or ip.startswith("172.27.")
        or ip.startswith("172.28.")
        or ip.startswith("172.29.")
        or ip.startswith("172.30.")
        or ip.startswith("172.31.")
    )


def extract_public_url(url: str) -> dict:
    parsed = urlparse(url)
    if parsed.scheme not in {"http", "https"} or not parsed.hostname:
        raise ValueError("只支持公开 http/https 网页")
    if not _is_public_host(parsed.hostname):
        raise ValueError("不允许采集本机或内网地址")

    response = requests.get(
        url,
        timeout=8,
        headers={"User-Agent": "SoyMasterAI/1.0 (+manual public webpage extraction)"},
    )
    response.raise_for_status()
    content_type = response.headers.get("content-type", "")
    if "text/html" not in content_type and "text/plain" not in content_type:
        raise ValueError("当前URL不是网页文本内容")
    if len(response.content) > 2_000_000:
        raise ValueError("网页内容过大，V1只支持轻量公开页面采集")

    if response.apparent_encoding:
        response.encoding = response.apparent_encoding
    soup = BeautifulSoup(response.text, "html.parser")
    for tag in soup(["script", "style", "noscript"]):
        tag.decompose()
    title = soup.title.get_text(" ", strip=True) if soup.title else ""
    h1 = soup.find("h1")
    heading = h1.get_text(" ", strip=True) if h1 else ""
    text = re.sub(r"\s+", " ", soup.get_text(" ", strip=True))
    emails = sorted(set(re.findall(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", text)))
    phones = sorted(set(re.findall(r"(?:\+?86[-\s]?)?(?:1[3-9]\d{9}|0\d{2,3}[-\s]?\d{7,8})", text)))
    address_match = re.search(r"地址[:：]?\s?(.{6,120}?)(?:电话|邮箱|E-mail|邮编|$)", text, re.IGNORECASE)
    address = address_match.group(1).strip() if address_match else ""
    matched_keywords = [keyword for keyword in SOY_KEYWORDS if keyword in text]

    company_name = heading or title or parsed.hostname
    return {
        "lead_source": "public_web",
        "company_name": company_name[:255],
        "phone": phones[0] if phones else None,
        "email": emails[0] if emails else None,
        "address": address,
        "website": f"{parsed.scheme}://{parsed.netloc}",
        "business_scope": "、".join(matched_keywords) if matched_keywords else title,
        "source_url": url,
        "raw_text": text[:6000],
        "status": "new",
    }
