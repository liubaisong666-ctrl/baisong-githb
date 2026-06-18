from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from app.api.deps import get_current_user
from app.core.database import get_db
from app.models import FollowUp, Lead, User
from app.schemas import FollowUpCreate, FollowUpOut


router = APIRouter(prefix="/leads/{lead_id}/follow-ups", tags=["follow-ups"])


@router.get("", response_model=list[FollowUpOut])
def list_followups(lead_id: int, db: Session = Depends(get_db), _: User = Depends(get_current_user)):
    return db.query(FollowUp).filter(FollowUp.lead_id == lead_id).order_by(FollowUp.created_at.desc()).all()


@router.post("", response_model=FollowUpOut)
def create_followup(
    lead_id: int,
    payload: FollowUpCreate,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    lead = db.get(Lead, lead_id)
    if not lead:
        raise HTTPException(status_code=404, detail="客户不存在")
    follow_up = FollowUp(
        lead_id=lead_id,
        follow_up_type=payload.follow_up_type,
        content=payload.content,
        result=payload.result,
        next_action=payload.next_action,
        next_follow_up_date=payload.next_follow_up_date,
    )
    lead.last_follow_up_at = datetime.utcnow()
    if payload.status:
        lead.status = payload.status
    db.add(follow_up)
    db.commit()
    db.refresh(follow_up)
    return follow_up

