from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from app.api.deps import get_current_user
from app.core.database import get_db
from app.models import User
from app.schemas import DiscoveryRequest, LeadOut
from app.services.discovery_agent import discover_public_leads


router = APIRouter(prefix="/discovery", tags=["discovery"])


@router.post("/public-search")
def public_search(payload: DiscoveryRequest, db: Session = Depends(get_db), _: User = Depends(get_current_user)):
    try:
        result = discover_public_leads(db, payload)
        return {
            **result,
            "created": [LeadOut.model_validate(lead) for lead in result["created"]],
        }
    except Exception as exc:
        db.rollback()
        return {
            "queries": [],
            "candidate_urls": [],
            "created": [],
            "created_count": 0,
            "errors": [{"url": "自动找客户", "message": str(exc)}],
            "existing_items": [],
            "existing_count": 0,
            "filtered_items": [],
            "filtered_count": 0,
            "failure_count": 1,
            "used_search_api": False,
            "search_provider": None,
            "zero_result_queries": [],
            "diagnostic_code": "discovery_failed",
            "message": "自动找客户处理失败，已拦截为可读错误。请稍后重试，或先减少提取数量/关闭自动AI评分。",
        }
