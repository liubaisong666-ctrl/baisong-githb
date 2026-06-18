from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from app.api.deps import get_current_user
from app.core.database import get_db
from app.models import Lead, User
from app.providers.public_web_page_provider import PublicWebPageProvider
from app.schemas import LeadOut, PublicUrlRequest


router = APIRouter(prefix="/scrape", tags=["public-web"])


@router.post("/public-url", response_model=LeadOut)
def scrape_public_url(payload: PublicUrlRequest, db: Session = Depends(get_db), _: User = Depends(get_current_user)):
    try:
        data = PublicWebPageProvider().extract(str(payload.url))[0]
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"公开网页采集失败：{exc}") from exc
    lead = Lead(**data)
    db.add(lead)
    db.commit()
    db.refresh(lead)
    return lead

