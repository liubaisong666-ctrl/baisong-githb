from datetime import datetime, timedelta
from sqlalchemy import func
from sqlalchemy.orm import Session
from app.models import FollowUp, Lead


def dashboard_summary(db: Session) -> dict:
    today = datetime.utcnow().date()
    week_start = datetime.utcnow() - timedelta(days=6)
    total = db.query(func.count(Lead.id)).scalar() or 0
    today_new = db.query(func.count(Lead.id)).filter(func.date(Lead.created_at) == today).scalar() or 0
    tier_rows = db.query(Lead.tier, func.count(Lead.id)).group_by(Lead.tier).all()
    tier_distribution = {tier or "未评分": count for tier, count in tier_rows}
    status_rows = db.query(Lead.status, func.count(Lead.id)).group_by(Lead.status).all()
    status_distribution = {status: count for status, count in status_rows}
    region_rows = (
        db.query(Lead.province, func.count(Lead.id))
        .filter(Lead.province.isnot(None))
        .group_by(Lead.province)
        .order_by(func.count(Lead.id).desc())
        .limit(10)
        .all()
    )
    trend_rows = (
        db.query(func.date(Lead.created_at).label("day"), func.count(Lead.id))
        .filter(Lead.created_at >= week_start)
        .group_by("day")
        .order_by("day")
        .all()
    )
    high_value = (
        db.query(Lead)
        .filter(Lead.tier.in_(["S", "A"]))
        .order_by(Lead.score.desc().nullslast(), Lead.created_at.desc())
        .limit(8)
        .all()
    )
    stale_cutoff = datetime.utcnow() - timedelta(days=3)
    recommended = (
        db.query(Lead)
        .filter(Lead.status.in_(["new", "contacted", "following", "quoted", "sample_sent"]))
        .filter((Lead.last_follow_up_at.is_(None)) | (Lead.last_follow_up_at < stale_cutoff))
        .order_by(Lead.score.desc().nullslast(), Lead.created_at.desc())
        .limit(8)
        .all()
    )
    pending_followups = (
        db.query(func.count(Lead.id))
        .filter(Lead.status.in_(["new", "contacted", "following", "quoted", "sample_sent"]))
        .scalar()
        or 0
    )
    return {
        "cards": {
            "total": total,
            "today_new": today_new,
            "s_count": tier_distribution.get("S", 0),
            "a_count": tier_distribution.get("A", 0),
            "b_count": tier_distribution.get("B", 0),
            "pending_followups": pending_followups,
            "deals": status_distribution.get("deal", 0),
            "followup_records": db.query(func.count(FollowUp.id)).scalar() or 0,
        },
        "tier_distribution": [{"name": key, "value": value} for key, value in tier_distribution.items()],
        "status_distribution": [{"name": key, "value": value} for key, value in status_distribution.items()],
        "region_distribution": [{"name": province, "value": count} for province, count in region_rows],
        "weekly_new_trend": [{"date": str(day), "count": count} for day, count in trend_rows],
        "high_value_leads": [
            {"id": lead.id, "company_name": lead.company_name, "score": lead.score, "tier": lead.tier, "reason": lead.ai_reason}
            for lead in high_value
        ],
        "recommended_today": [
            {
                "id": lead.id,
                "company_name": lead.company_name,
                "score": lead.score,
                "tier": lead.tier,
                "recommended_next_action": lead.recommended_next_action or "建议先确认近期采购计划。",
            }
            for lead in recommended
        ],
    }

