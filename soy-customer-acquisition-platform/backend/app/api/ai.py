from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from app.api.deps import get_current_user
from app.core.database import get_db
from app.models import Lead, User
from app.schemas import AiScriptOut, BatchScoreRequest, GenerateScriptRequest, LeadOut
from app.services.ai_service import generate_sales_script, score_lead


router = APIRouter(prefix="/ai", tags=["ai"])


@router.post("/score-lead/{lead_id}", response_model=LeadOut)
def score_one_lead(lead_id: int, db: Session = Depends(get_db), _: User = Depends(get_current_user)):
    lead = db.get(Lead, lead_id)
    if not lead:
        raise HTTPException(status_code=404, detail="客户不存在")
    return score_lead(db, lead)


@router.post("/score-leads/batch")
def score_leads_batch(payload: BatchScoreRequest, db: Session = Depends(get_db), _: User = Depends(get_current_user)):
    query = db.query(Lead)
    if payload.lead_ids:
        query = query.filter(Lead.id.in_(payload.lead_ids))
    else:
        query = query.filter(Lead.score.is_(None)).order_by(Lead.created_at.desc()).limit(payload.limit)
    leads = query.all()
    results = []
    for lead in leads:
        results.append(LeadOut.model_validate(score_lead(db, lead)))
    return {"scored": len(results), "leads": results}


@router.post("/generate-script/{lead_id}", response_model=AiScriptOut)
def generate_script(
    lead_id: int,
    payload: GenerateScriptRequest,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    lead = db.get(Lead, lead_id)
    if not lead:
        raise HTTPException(status_code=404, detail="客户不存在")
    return generate_sales_script(db, lead, payload.scenario)


@router.post("/summarize-lead/{lead_id}")
def summarize_lead(lead_id: int, db: Session = Depends(get_db), _: User = Depends(get_current_user)):
    lead = db.get(Lead, lead_id)
    if not lead:
        raise HTTPException(status_code=404, detail="客户不存在")
    return {
        "summary": f"{lead.company_name}，主营：{lead.business_scope or '暂无'}，等级：{lead.tier or '未评分'}，建议：{lead.recommended_next_action or '建议先完成AI评分。'}"
    }


@router.post("/recommend-next-action/{lead_id}")
def recommend_next_action(lead_id: int, db: Session = Depends(get_db), _: User = Depends(get_current_user)):
    lead = db.get(Lead, lead_id)
    if not lead:
        raise HTTPException(status_code=404, detail="客户不存在")
    return {"recommended_next_action": lead.recommended_next_action or "建议先电话或微信确认近期大豆、脱皮豆瓣采购需求。"}

