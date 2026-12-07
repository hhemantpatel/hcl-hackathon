from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import text
from sqlalchemy.orm import Session
from app.core.database import get_db

router = APIRouter(prefix="/plans", tags=["Catalogue"])

@router.get("")
def list_plans(db: Session = Depends(get_db)):
    rows = db.execute(text("SELECT id, code, name, tier, base_premium, min_sum_insured, max_sum_insured, waiting_period_days, co_pay_percent, room_rent_limit FROM insurance_plans WHERE active = true ORDER BY base_premium ASC")).fetchall()
    return [
        {
            "id": str(r.id),
            "code": r.code,
            "name": r.name,
            "tier": r.tier,
            "basePremium": float(r.base_premium),
            "minSumInsured": float(r.min_sum_insured),
            "maxSumInsured": float(r.max_sum_insured),
            "waitingPeriodDays": r.waiting_period_days,
            "coPayPercent": float(r.co_pay_percent),
            "roomRentLimit": r.room_rent_limit,
            "latestWordingVersion": "v1.0",
        }
        for r in rows
    ]

@router.get("/{plan_id}")
def get_plan(plan_id: str, db: Session = Depends(get_db)):
    r = db.execute(text("SELECT id, code, name, tier, base_premium, min_sum_insured, max_sum_insured, waiting_period_days, co_pay_percent, room_rent_limit FROM insurance_plans WHERE id = :id"), {"id": plan_id}).fetchone()
    if not r:
        raise HTTPException(status_code=404, detail="Plan not found")
    return {
        "id": str(r.id),
        "code": r.code,
        "name": r.name,
        "tier": r.tier,
        "basePremium": float(r.base_premium),
        "minSumInsured": float(r.min_sum_insured),
        "maxSumInsured": float(r.max_sum_insured),
        "waitingPeriodDays": r.waiting_period_days,
        "coPayPercent": float(r.co_pay_percent),
        "roomRentLimit": r.room_rent_limit,
        "latestWordingVersion": "v1.0",
    }
