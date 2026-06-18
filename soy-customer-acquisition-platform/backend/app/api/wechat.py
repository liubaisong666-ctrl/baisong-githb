from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.database import get_db
from app.models import Lead, User
from app.schemas import LeadOut
from app.services.ai_service import generate_wechat_prepare


router = APIRouter(prefix="/wechat", tags=["wechat"])


HIGH_VALUE_TYPES = ["豆腐厂", "豆制品厂", "腐竹厂", "豆浆厂", "食品加工厂", "植物蛋白"]
PRODUCT_KEYWORDS = ["大豆", "豆瓣", "脱皮豆瓣", "豆腐专用", "40蛋白", "45蛋白", "豆制品"]
WECHAT_EXCLUDED_STATUSES = {"deal", "closed", "invalid"}


def _priority_score(lead: Lead) -> int:
    score = lead.score or 0
    text = " ".join([lead.company_name or "", lead.customer_type or "", lead.business_scope or "", lead.raw_text or ""])
    if lead.tier == "S":
        score += 30
    elif lead.tier == "A":
        score += 20
    elif lead.tier == "B":
        score += 10
    if lead.wechat:
        score += 18
    if lead.phone:
        score += 10
    if lead.purchase_probability == "high":
        score += 12
    if any(keyword in text for keyword in HIGH_VALUE_TYPES):
        score += 15
    if any(keyword in text for keyword in PRODUCT_KEYWORDS):
        score += 10
    if lead.status in {"new", "contacted"}:
        score += 5
    return score


def _contact_hint(lead: Lead) -> str:
    if lead.wechat:
        return "有微信号，优先复制微信添加。"
    if lead.phone:
        return "没有微信号，建议先用电话确认采购负责人并请求加微信。"
    if lead.email:
        return "没有电话/微信，可先用邮件获取采购联系人微信。"
    return "联系方式不完整，建议先补充公开联系方式。"


@router.get("/workbench")
def wechat_workbench(
    limit: int = Query(default=50, ge=1, le=200),
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    leads = (
        db.query(Lead)
        .filter(Lead.status.notin_(WECHAT_EXCLUDED_STATUSES))
        .filter((Lead.tier.in_(["S", "A", "B"])) | (Lead.score >= 65))
        .order_by(Lead.score.desc().nullslast(), Lead.created_at.desc())
        .limit(200)
        .all()
    )
    items = []
    for lead in leads:
        items.append(
            {
                "lead": LeadOut.model_validate(lead),
                "priority_score": _priority_score(lead),
                "contact_hint": _contact_hint(lead),
                "reason": lead.ai_reason or lead.recommended_next_action or "建议先完成AI评分，再判断是否适合微信跟进。",
            }
        )
    items.sort(key=lambda item: item["priority_score"], reverse=True)
    return {
        "items": items[:limit],
        "total": len(items),
        "message": "已按客户等级、分数、联系方式完整度和豆制品行业匹配度排序。",
    }


@router.post("/prepare/{lead_id}")
def prepare_wechat_script(
    lead_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    lead = db.get(Lead, lead_id)
    if not lead:
        raise HTTPException(status_code=404, detail="客户不存在")
    return generate_wechat_prepare(db, lead)
