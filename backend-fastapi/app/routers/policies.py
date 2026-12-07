from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.orm import Session
from app.core.database import get_db
from app.security import get_current_user

router = APIRouter(prefix="/policies", tags=["Policies"])

@router.get("")
def list_my_policies(user: dict = Depends(get_current_user), db: Session = Depends(get_db)):
    rows = db.execute(
        text("""
            SELECT p.id, p.policy_number, p.wording_version, p.sum_insured,
                   p.annual_premium, p.start_date, p.end_date, p.status,
                   ip.name AS plan_name, ip.tier AS plan_tier
            FROM policies p
            JOIN insurance_plans ip ON ip.id = p.plan_id
            WHERE p.user_id = :uid
            ORDER BY p.start_date DESC
        """),
        {"uid": user["id"]},
    ).fetchall()
    return [
        {
            "id": str(r.id),
            "policyNumber": r.policy_number,
            "planName": r.plan_name,
            "planTier": r.plan_tier,
            "wordingVersion": r.wording_version,
            "sumInsured": float(r.sum_insured),
            "annualPremium": float(r.annual_premium),
            "startDate": str(r.start_date),
            "endDate": str(r.end_date),
            "status": r.status,
        }
        for r in rows
    ]
