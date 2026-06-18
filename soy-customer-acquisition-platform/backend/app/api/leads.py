from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import or_
from sqlalchemy.orm import Session
from app.api.deps import get_current_user
from app.core.database import get_db
from app.models import Lead, User
from app.schemas import LeadCreate, LeadOut, LeadUpdate


router = APIRouter(prefix="/leads", tags=["leads"])


@router.get("", response_model=list[LeadOut])
def list_leads(
    tier: str | None = Query(default=None),
    status: str | None = Query(default=None),
    province: str | None = Query(default=None),
    keyword: str | None = Query(default=None),
    sort: str = Query(default="-score"),
    limit: int = Query(default=100, le=500),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    query = db.query(Lead)
    if tier:
        query = query.filter(Lead.tier == tier)
    if status:
        query = query.filter(Lead.status == status)
    if province:
        query = query.filter(Lead.province.ilike(f"%{province}%"))
    if keyword:
        like = f"%{keyword}%"
        query = query.filter(
            or_(
                Lead.company_name.ilike(like),
                Lead.business_scope.ilike(like),
                Lead.customer_type.ilike(like),
                Lead.raw_text.ilike(like),
            )
        )
    if sort == "-score":
        query = query.order_by(Lead.score.desc().nullslast(), Lead.created_at.desc())
    elif sort == "score":
        query = query.order_by(Lead.score.asc().nullsfirst(), Lead.created_at.desc())
    else:
        query = query.order_by(Lead.created_at.desc())
    return query.offset(offset).limit(limit).all()


@router.post("", response_model=LeadOut)
def create_lead(payload: LeadCreate, db: Session = Depends(get_db), _: User = Depends(get_current_user)):
    lead = Lead(**payload.model_dump())
    db.add(lead)
    db.commit()
    db.refresh(lead)
    return lead


@router.get("/{lead_id}", response_model=LeadOut)
def get_lead(lead_id: int, db: Session = Depends(get_db), _: User = Depends(get_current_user)):
    lead = db.get(Lead, lead_id)
    if not lead:
        raise HTTPException(status_code=404, detail="客户不存在")
    return lead


@router.put("/{lead_id}", response_model=LeadOut)
def update_lead(lead_id: int, payload: LeadUpdate, db: Session = Depends(get_db), _: User = Depends(get_current_user)):
    lead = db.get(Lead, lead_id)
    if not lead:
        raise HTTPException(status_code=404, detail="客户不存在")
    for key, value in payload.model_dump(exclude_unset=True).items():
        setattr(lead, key, value)
    db.commit()
    db.refresh(lead)
    return lead


@router.delete("/{lead_id}")
def delete_lead(lead_id: int, db: Session = Depends(get_db), _: User = Depends(get_current_user)):
    lead = db.get(Lead, lead_id)
    if not lead:
        raise HTTPException(status_code=404, detail="客户不存在")
    db.delete(lead)
    db.commit()
    return {"message": "已删除客户"}

