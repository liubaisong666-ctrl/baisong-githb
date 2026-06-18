from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.config import get_settings
from app.core.crypto import decrypt_secret
from app.core.database import get_db
from app.models import SystemSetting, User
from app.services.discovery_agent import _mask_key, _safe_log, serpapi_raw_search


router = APIRouter(tags=["debug"])


def _db_setting(db: Session, key: str, decrypt: bool = False) -> str:
    item = db.query(SystemSetting).filter(SystemSetting.key == key).first()
    if not item:
        return ""
    if item.is_secret and decrypt:
        return decrypt_secret(item.value)
    return item.value or ""


@router.get("/test-serpapi")
def test_serpapi_raw(db: Session = Depends(get_db), _: User = Depends(get_current_user)):
    settings = get_settings()
    env_key = settings.search_api_key.strip()
    db_key = _db_setting(db, "search_api_key", decrypt=True).strip()
    api_key = env_key or db_key
    source = "env" if env_key else "database"

    _safe_log(
        f"[SerpAPI:test] SEARCH_API_KEY source={source} len={len(api_key)} masked={_mask_key(api_key)}",
    )
    if not api_key:
        raise HTTPException(status_code=400, detail="SEARCH_API_KEY 未配置，无法测试 SerpAPI。")

    try:
        raw = serpapi_raw_search(api_key=api_key, query="soybean importer usa", limit=10)
        return {
            "ok": True,
            "source": source,
            "key_loaded": bool(api_key),
            "key_length": len(api_key),
            "key_masked": _mask_key(api_key),
            "endpoint": "https://serpapi.com/search.json",
            "params": {"q": "soybean importer usa", "engine": "google", "api_key": "***"},
            "raw": raw,
        }
    except Exception as exc:
        response = getattr(exc, "response", None)
        raise HTTPException(
            status_code=400,
            detail={
                "message": "SerpAPI 原始测试失败",
                "source": source,
                "key_loaded": bool(api_key),
                "key_length": len(api_key),
                "key_masked": _mask_key(api_key),
                "status_code": getattr(response, "status_code", None),
                "raw": (getattr(response, "text", "") or str(exc))[:4000],
            },
        ) from exc
