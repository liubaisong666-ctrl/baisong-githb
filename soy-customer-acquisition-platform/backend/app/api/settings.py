import os
import re
from pathlib import Path
from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from openai import OpenAI
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.config import get_settings
from app.core.crypto import decrypt_secret, encrypt_secret
from app.core.database import get_db
from app.models import SystemSetting, User
from app.schemas import SettingsUpdate
from app.services.discovery_agent import test_search_api_connection


router = APIRouter(prefix="/settings", tags=["settings"])

SECRET_KEYS = {"search_api_key"}
ENV_AI_KEYS = {"ai_api_key", "ai_base_url", "ai_model_name", "openai_api_key", "openai_base_url", "openai_model", "model_name"}
ENV_KEY_MAP = {
    "ai_api_key": "AI_API_KEY",
    "ai_base_url": "AI_BASE_URL",
    "ai_model_name": "AI_MODEL_NAME",
    "openai_api_key": "OPENAI_API_KEY",
    "openai_base_url": "OPENAI_BASE_URL",
    "model_name": "MODEL_NAME",
    "openai_model": "MODEL_NAME",
}

DEFAULT_SETTINGS = {
    "ai_api_key": "",
    "ai_base_url": "https://api.openai.com/v1",
    "ai_model_name": "gpt-4o-mini",
    "openai_api_key": "",
    "openai_base_url": "https://api.openai.com/v1",
    "openai_model": "gpt-4o-mini",
    "model_name": "gpt-4o-mini",
    "openai_max_tokens": "1200",
    "company_intro": "我们长期供应食品级大豆、大豆豆瓣、脱皮豆瓣、豆腐专用豆瓣和40-45蛋白豆瓣。",
    "product_intro": "长期供应大豆豆瓣、脱皮豆瓣、豆腐专用豆瓣、40-45蛋白豆瓣和大豆原料，适合豆腐厂、豆制品厂、腐竹厂，可寄样品，可按需求报价。",
    "sales_name": "销售经理",
    "sales_phone": "",
    "shipping_region": "东北、山东、河南等产区",
    "product_points": "大豆豆瓣,脱皮豆瓣,豆腐专用豆瓣,40蛋白,45蛋白,食品级大豆,干净无灰尘,杂质少,可寄样,长期稳定供货",
    "search_provider": "qianfan",
    "search_api_key": "",
    "search_api_endpoint": "",
}

COMMON_BASE_URLS = [
    "https://api.openai.com/v1",
    "https://api.deepseek.com",
    "https://openrouter.ai/api/v1",
    "https://api.siliconflow.cn/v1",
    "https://rkapi.com/v1",
    "https://api.rkapi.com/v1",
]
COMMON_MODELS = [
    "gpt-4o",
    "gpt-4o-mini",
    "gpt-4.1",
    "gpt-4.1-mini",
    "gpt-5.4",
    "gpt-5.3-codex",
    "deepseek-chat",
    "deepseek-reasoner",
]

MASK_PREFIX = "已配置："


class AiConfigPayload(BaseModel):
    api_key: str | None = None
    base_url: str | None = None
    model_name: str | None = None


class SearchConfigPayload(BaseModel):
    provider: str | None = None
    api_key: str | None = None
    test_query: str | None = None


def get_env_file_path() -> Path:
    explicit_path = os.getenv("SOYMASTER_ENV_FILE")
    if explicit_path:
        return Path(explicit_path)

    source_path = Path(__file__).resolve()
    candidates = [
        Path.cwd() / ".env",
        Path.cwd().parent / ".env",
        source_path.parents[2] / ".env",
        source_path.parents[3] / ".env",
    ]
    for candidate in candidates:
        if candidate.exists():
            return candidate
    return candidates[0]


def format_env_value(value: str) -> str:
    if value == "":
        return ""
    if any(char in value for char in [' ', '#', '"', "'", "\n", "\r"]):
        escaped = value.replace("\\", "\\\\").replace('"', '\\"')
        return f'"{escaped}"'
    return value


def write_env_values(updates: dict[str, str]) -> None:
    env_path = get_env_file_path()
    env_path.parent.mkdir(parents=True, exist_ok=True)
    lines = env_path.read_text(encoding="utf-8").splitlines() if env_path.exists() else []
    remaining = dict(updates)
    next_lines: list[str] = []

    for line in lines:
        stripped = line.strip()
        if not stripped or stripped.startswith("#") or "=" not in line:
            next_lines.append(line)
            continue
        key = line.split("=", 1)[0].strip()
        if key in remaining:
            next_lines.append(f"{key}={format_env_value(remaining.pop(key) or '')}")
        else:
            next_lines.append(line)

    if remaining and next_lines and next_lines[-1].strip():
        next_lines.append("")
    for key, value in remaining.items():
        next_lines.append(f"{key}={format_env_value(value or '')}")

    env_path.write_text("\n".join(next_lines).rstrip() + "\n", encoding="utf-8")
    for key, value in updates.items():
        os.environ[key] = value
    get_settings.cache_clear()


def mask_secret(value: str) -> str:
    return f"{MASK_PREFIX}{value[:6]}...{value[-4:]}" if value else ""


def env_ai_settings() -> dict[str, str]:
    settings = get_settings()
    return {
        "ai_api_key": mask_secret(settings.effective_ai_api_key),
        "ai_base_url": settings.effective_ai_base_url,
        "ai_model_name": settings.effective_ai_model_name,
        "openai_api_key": mask_secret(settings.effective_ai_api_key),
        "openai_base_url": settings.effective_ai_base_url,
        "openai_model": settings.effective_ai_model_name,
        "model_name": settings.effective_ai_model_name,
        "env_file_path": str(get_env_file_path()),
    }


def current_ai_config() -> dict[str, str]:
    settings = get_settings()
    api_key = settings.effective_ai_api_key
    source = "AI_API_KEY" if settings.ai_api_key else "OPENAI_API_KEY" if settings.openai_api_key else "empty"
    return {
        "api_key": api_key,
        "base_url": settings.effective_ai_base_url,
        "model_name": settings.effective_ai_model_name,
        "source": source,
    }


def public_ai_config() -> dict[str, str]:
    config = current_ai_config()
    return {
        "api_key": mask_secret(config["api_key"]),
        "base_url": config["base_url"],
        "model_name": config["model_name"],
        "source": config.get("source", "empty"),
        "env_file_path": str(get_env_file_path()),
    }


def clean_ai_payload(payload: AiConfigPayload, current: dict[str, str] | None = None) -> dict[str, str]:
    current_config = current or current_ai_config()
    api_key = "" if payload.api_key is None else payload.api_key.strip()
    if api_key.startswith(MASK_PREFIX):
        api_key = current_config["api_key"]
    base_url = (payload.base_url or current_config["base_url"] or DEFAULT_SETTINGS["openai_base_url"]).strip()
    model_name = (payload.model_name or current_config["model_name"] or DEFAULT_SETTINGS["model_name"]).strip()
    return {"api_key": api_key, "base_url": base_url.rstrip("/"), "model_name": model_name}


def save_ai_config(config: dict[str, str]) -> None:
    write_env_values(
        {
            "AI_API_KEY": config["api_key"],
            "AI_BASE_URL": config["base_url"],
            "AI_MODEL_NAME": config["model_name"],
            "OPENAI_API_KEY": "",
            "OPENAI_BASE_URL": config["base_url"],
            "MODEL_NAME": config["model_name"],
        }
    )


def get_optional_setting_value(db: Session, key: str, decrypt: bool = False) -> str | None:
    setting = db.query(SystemSetting).filter(SystemSetting.key == key).first()
    if not setting:
        return None
    if setting.is_secret and decrypt:
        return decrypt_secret(setting.value)
    return setting.value or ""


def get_setting_value(db: Session, key: str, decrypt: bool = False) -> str:
    value = get_optional_setting_value(db, key, decrypt)
    if value is None:
        return DEFAULT_SETTINGS.get(key, "")
    return value


def upsert_setting(db: Session, key: str, value: str, is_secret: bool = False) -> SystemSetting:
    setting = db.query(SystemSetting).filter(SystemSetting.key == key).first()
    stored_value = encrypt_secret(value) if is_secret and value else value
    if not setting:
        setting = SystemSetting(key=key, value=stored_value, is_secret=is_secret)
        db.add(setting)
    else:
        if is_secret and not value:
            return setting
        setting.value = stored_value
        setting.is_secret = is_secret
    return setting


def current_search_config(db: Session) -> dict[str, str]:
    settings = get_settings()
    db_provider = get_optional_setting_value(db, "search_provider")
    db_key = get_optional_setting_value(db, "search_api_key", decrypt=True)
    provider = (settings.search_provider or db_provider or "qianfan").strip().lower()
    if db_key and db_key == settings.effective_ai_api_key:
        db_key = ""
    api_key = (settings.search_api_key or db_key or "").strip()
    return {
        "provider": provider,
        "api_key": api_key,
        "source": "env" if settings.search_api_key else "database" if db_key else "empty",
    }


def public_search_config(db: Session) -> dict[str, str]:
    config = current_search_config(db)
    key_warning = ""
    if config["provider"] in {"qianfan", "baidu_qianfan", "baidu"} and re.fullmatch(r"[a-fA-F0-9]{64}", config["api_key"] or ""):
        key_warning = "当前保存的 Key 看起来像原 SerpAPI Key。百度千帆需要填写千帆控制台提供的 API Key。"
    return {
        "provider": config["provider"],
        "api_key": mask_secret(config["api_key"]),
        "test_query": "豆腐厂 大豆豆瓣 采购 联系电话",
        "source": config.get("source", "empty"),
        "key_warning": key_warning,
    }


def clean_search_payload(payload: SearchConfigPayload, current: dict[str, str]) -> dict[str, str]:
    api_key = "" if payload.api_key is None else payload.api_key.strip()
    if not api_key or api_key.startswith(MASK_PREFIX):
        api_key = current["api_key"]
    provider = (payload.provider or current.get("provider") or "qianfan").strip().lower()
    test_query = (payload.test_query or "豆腐厂 大豆豆瓣 采购 联系电话").strip()
    return {"provider": provider, "api_key": api_key, "test_query": test_query}


def build_ai_error_detail(exc: Exception) -> str:
    lower = str(exc).lower()
    if any(marker in lower for marker in ["invalid_api_key", "incorrect api key", "authentication", "unauthorized", "401"]):
        return "Key错误：API Key 无效，或第三方平台认证失败。请检查 Key 是否完整、是否属于当前平台。"
    if any(marker in lower for marker in ["insufficient_quota", "quota", "billing", "balance", "insufficient_user_balance"]):
        return "余额不足：API Key 可识别，但账户余额、额度或账单状态不可用。请确认平台账户还有可用余额。"
    if "model" in lower and any(marker in lower for marker in ["not found", "does not exist", "invalid", "unavailable", "unknown"]):
        return "模型不存在：请检查 Model Name 是否是当前平台支持的模型。"
    if any(marker in lower for marker in ["connection", "connect", "timeout", "network", "name resolution", "nodename", "404"]):
        return "Base URL错误：API 地址或网络不可用。请检查 Base URL、网络连接和第三方平台服务状态。"
    if any(marker in lower for marker in ["not supported", "unsupported", "not compatible", "html", "405", "method not allowed"]):
        return "中转站不兼容OpenAI格式：该地址没有按 OpenAI-Compatible 格式返回。"
    return "API测试失败：请检查 API Key、Base URL、Model Name 是否匹配同一个平台。"


def build_search_error_detail(exc: Exception) -> str:
    response = getattr(exc, "response", None)
    status_code = getattr(response, "status_code", None)
    raw_detail = ""
    if response is not None:
        raw_detail = (getattr(response, "text", "") or "")[:800]
    lower = str(exc).lower()
    if "暂不支持的搜索服务商" in str(exc) or "unsupported provider" in lower:
        return "搜索服务商还没有被当前后端识别。请重启后端服务后再测试百度千帆。"
    if status_code in {401, 403} or any(marker in lower for marker in ["unauthorized", "forbidden", "invalid key", "invalid_api_key"]):
        return f"Key错误：搜索 API Key 无效、没权限或额度不可用。搜索平台原始返回：{raw_detail}" if raw_detail else "Key错误：搜索 API Key 无效、没权限或额度不可用。"
    if status_code == 429 or any(marker in lower for marker in ["quota", "billing", "balance", "rate limit", "too many requests"]):
        return "余额不足或调用太频繁：请检查搜索平台余额、套餐额度或稍后再试。"
    if status_code == 404 or any(marker in lower for marker in ["name resolution", "nodename", "connection", "connect", "timeout", "network"]):
        return "Base URL错误：搜索接口地址或网络不可用。请确认填的是搜索接口地址，不是 AI 聊天接口地址。"
    if status_code in {400, 405, 415}:
        return "中转站不兼容搜索格式：该接口没有接受常见的 q/query 请求格式。"
    if "没有解析到url" in lower or "不是json" in lower or "不兼容" in str(exc):
        return "中转站不兼容搜索格式：接口没有返回可解析的 JSON 搜索结果。"
    if status_code:
        return f"搜索接口返回 {status_code}：请检查 API Key、接口地址和平台状态。原始返回：{raw_detail}" if raw_detail else f"搜索接口返回 {status_code}：请检查 API Key、接口地址和平台状态。"
    detail = str(exc)
    return f"搜索接口测试失败：请检查搜索 API Key、接口地址和网络。错误详情：{detail[:300]}" if detail else "搜索接口测试失败：请检查搜索 API Key、接口地址和网络。"


def save_search_config(db: Session, config: dict[str, str]) -> None:
    upsert_setting(db, "search_provider", config["provider"], False)
    upsert_setting(db, "search_api_key", config["api_key"], True)
    db.commit()
    write_env_values(
        {
            "SEARCH_PROVIDER": config["provider"],
            "SEARCH_API_KEY": config["api_key"],
        }
    )


def try_list_models(api_key: str, base_url: str) -> list[str]:
    client = OpenAI(api_key=api_key, base_url=base_url, timeout=10)
    models = client.models.list()
    model_ids = sorted({item.id for item in models.data if getattr(item, "id", None)})
    return model_ids


def try_chat_model(api_key: str, base_url: str, model_name: str) -> str:
    client = OpenAI(api_key=api_key, base_url=base_url, timeout=20)
    messages = [
        {"role": "system", "content": "只回复JSON。"},
        {"role": "user", "content": '{"ok": true}'},
    ]
    attempts: list[dict[str, Any]] = [
        {
            "name": "json_object",
            "kwargs": {
                "model": model_name,
                "messages": messages,
                "temperature": 0,
                "max_tokens": 20,
                "response_format": {"type": "json_object"},
            },
        },
        {
            "name": "plain_chat",
            "kwargs": {
                "model": model_name,
                "messages": messages,
                "temperature": 0,
                "max_tokens": 20,
            },
        },
        {
            "name": "minimal",
            "kwargs": {
                "model": model_name,
                "messages": messages,
            },
        },
    ]
    errors: list[str] = []
    response = None
    for attempt in attempts:
        try:
            response = client.chat.completions.create(**attempt["kwargs"])
            break
        except Exception as exc:
            errors.append(f"{attempt['name']}: {exc}")
            lower = str(exc).lower()
            if attempt["name"] == "json_object" and any(marker in lower for marker in ["response_format", "json", "unsupported", "not supported"]):
                continue
            if attempt["name"] == "plain_chat" and any(marker in lower for marker in ["max_tokens", "temperature", "unsupported", "not supported"]):
                continue
            if any(marker in lower for marker in ["connection", "timeout", "temporarily", "rate limit", "429"]):
                continue
            if attempt["name"] == "minimal":
                raise
            raise
    if response is None:
        raise RuntimeError("; ".join(errors[-3:]))
    return (response.choices[0].message.content or "")[:80]


def test_ai_config(config: dict[str, str]) -> dict[str, Any]:
    if not config["api_key"]:
        raise HTTPException(status_code=400, detail="Key无效：请先粘贴 API Key。")
    if not config["base_url"]:
        raise HTTPException(status_code=400, detail="Base URL错误：请填写 Base URL，或使用自动检测。")
    if not config["model_name"]:
        raise HTTPException(status_code=400, detail="模型名错误：请填写 Model Name，或使用自动检测。")
    try:
        sample = try_chat_model(config["api_key"], config["base_url"], config["model_name"])
        return {
            "ok": True,
            "message": "测试连接成功，AI功能已经可以使用。",
            "diagnostic_code": "ok",
            "base_url": config["base_url"],
            "model_name": config["model_name"],
            "sample": sample,
        }
    except Exception as exc:
        raise HTTPException(status_code=400, detail=build_ai_error_detail(exc)) from exc


def detect_base_url(api_key: str, base_url: str) -> dict[str, Any]:
    result: dict[str, Any] = {"base_url": base_url, "ok": False, "models": [], "tested_models": [], "error": ""}
    try:
        models = try_list_models(api_key, base_url)
        result["models"] = models
        if models:
            result["ok"] = True
            result["method"] = "models"
            return result
    except Exception as exc:
        result["error"] = build_ai_error_detail(exc)

    for model_name in COMMON_MODELS:
        try:
            sample = try_chat_model(api_key, base_url, model_name)
            result.update({"ok": True, "method": "chat", "model_name": model_name, "sample": sample})
            return result
        except Exception as exc:
            result["tested_models"].append(model_name)
            result["error"] = build_ai_error_detail(exc)

    return result


@router.get("")
def list_settings(db: Session = Depends(get_db), _: User = Depends(get_current_user)):
    result = {}
    for key, default in DEFAULT_SETTINGS.items():
        if key in ENV_AI_KEYS:
            continue
        setting = db.query(SystemSetting).filter(SystemSetting.key == key).first()
        if setting and setting.is_secret:
            decrypted = decrypt_secret(setting.value)
            result[key] = mask_secret(decrypted)
        else:
            result[key] = setting.value if setting else default
    return {**result, **env_ai_settings()}


@router.get("/ai")
def get_ai_settings(_: User = Depends(get_current_user)):
    return public_ai_config()


@router.put("/ai")
def update_ai_settings(payload: AiConfigPayload, _: User = Depends(get_current_user)):
    config = clean_ai_payload(payload)
    save_ai_config(config)
    return {"message": "AI接口设置已保存", **public_ai_config()}


@router.post("/ai/test")
def test_ai_settings_payload(payload: AiConfigPayload, _: User = Depends(get_current_user)):
    config = clean_ai_payload(payload)
    return test_ai_config(config)


@router.post("/ai/auto-detect")
def auto_detect_ai_settings(payload: AiConfigPayload, _: User = Depends(get_current_user)):
    current = current_ai_config()
    api_key = (payload.api_key or "").strip()
    if api_key.startswith(MASK_PREFIX):
        api_key = current["api_key"]
    if not api_key:
        raise HTTPException(status_code=400, detail="Key无效：请先粘贴 API Key。")

    requested_base_url = (payload.base_url or "").strip().rstrip("/")
    base_urls = [requested_base_url] if requested_base_url else COMMON_BASE_URLS
    attempts = [detect_base_url(api_key, base_url) for base_url in base_urls]
    success = next((attempt for attempt in attempts if attempt["ok"]), None)
    if not success:
        last_error = attempts[-1]["error"] if attempts else "网络连接失败：没有可测试的 Base URL。"
        raise HTTPException(status_code=400, detail=last_error)

    models = success.get("models") or []
    requested_model = (payload.model_name or "").strip()
    if models:
        selected_model = requested_model if requested_model in models else models[0]
        message = "自动检测成功，已获取到模型列表，请选择一个可用模型后保存。"
    else:
        selected_model = success.get("model_name") or requested_model
        message = f"自动检测成功，/models 不可用，已测试可用模型 {selected_model}。"

    return {
        "ok": True,
        "message": message,
        "base_url": success["base_url"],
        "model_name": selected_model,
        "models": models,
        "method": success.get("method"),
        "attempts": attempts,
    }


@router.get("/search")
def get_search_settings(db: Session = Depends(get_db), _: User = Depends(get_current_user)):
    return public_search_config(db)


@router.put("/search")
def update_search_settings(payload: SearchConfigPayload, db: Session = Depends(get_db), _: User = Depends(get_current_user)):
    config = clean_search_payload(payload, current_search_config(db))
    save_search_config(db, config)
    return {"message": "搜索接口设置已保存", **public_search_config(db)}


@router.post("/search/test")
def test_search_settings_payload(payload: SearchConfigPayload, db: Session = Depends(get_db), _: User = Depends(get_current_user)):
    config = clean_search_payload(payload, current_search_config(db))
    if not config["api_key"]:
        raise HTTPException(status_code=400, detail="搜索引擎API未配置，无法联网找客户。请先填写 SEARCH_API_KEY。")
    try:
        result = test_search_api_connection(
            provider=config["provider"],
            api_key=config["api_key"],
            query=config["test_query"],
            limit=3,
        )
        return {"message": "搜索接口连接成功，自动找客户可以使用。", **result}
    except Exception as exc:
        raise HTTPException(status_code=400, detail=build_search_error_detail(exc)) from exc


@router.put("")
def update_settings(payload: SettingsUpdate, db: Session = Depends(get_db), _: User = Depends(get_current_user)):
    env_updates: dict[str, str] = {}
    for key, env_key in ENV_KEY_MAP.items():
        if key not in payload.settings:
            continue
        clean_value = "" if payload.settings[key] is None else str(payload.settings[key]).strip()
        if key == "openai_api_key" and clean_value.startswith(MASK_PREFIX):
            continue
        if key == "openai_base_url" and not clean_value:
            clean_value = DEFAULT_SETTINGS["openai_base_url"]
        if key in {"model_name", "openai_model"} and not clean_value:
            clean_value = DEFAULT_SETTINGS["model_name"]
        env_updates[env_key] = clean_value

    if env_updates:
        write_env_values(env_updates)

    for key, value in payload.settings.items():
        if key in ENV_AI_KEYS or key not in DEFAULT_SETTINGS:
            continue
        clean_value = "" if value is None else str(value).strip()
        if key in SECRET_KEYS and clean_value.startswith(MASK_PREFIX):
            continue
        upsert_setting(db, key, clean_value, key in SECRET_KEYS)
    db.commit()
    return {"message": "设置已保存"}


@router.post("/test-ai")
def test_ai_settings(_: Session = Depends(get_db), __: User = Depends(get_current_user)):
    config = current_ai_config()
    return test_ai_config(config)


@router.post("/test-openai")
def test_openai_settings(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    return test_ai_settings(db, user)


@router.post("/test-search")
def test_search_settings(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    config = current_search_config(db)
    payload = SearchConfigPayload(provider=config["provider"], api_key=mask_secret(config["api_key"]))
    return test_search_settings_payload(payload, db, user)
