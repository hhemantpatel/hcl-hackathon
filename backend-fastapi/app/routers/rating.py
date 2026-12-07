from decimal import Decimal, ROUND_HALF_UP
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import text
from sqlalchemy.orm import Session
from app.core.database import get_db

router = APIRouter(prefix="/rating", tags=["Rating Engine"])

class RatingReq(BaseModel):
    planId: str
    sumInsured: Decimal = Field(ge=Decimal("100000.00"))
    primaryApplicantAge: int = Field(ge=18, le=85)
    familyMembersCount: int = Field(ge=1, le=8)
    includeMaternityRider: bool = False
    includeCriticalIllnessRider: bool = False

def calculate_decimal_premium(base_premium: Decimal, req: RatingReq) -> dict:
    scaled_base = (base_premium * (req.sumInsured / Decimal("500000.00"))).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    age_rate = Decimal("0") if req.primaryApplicantAge <= 30 else (Decimal("0.15") if req.primaryApplicantAge <= 45 else (Decimal("0.35") if req.primaryApplicantAge <= 60 else Decimal("0.60")))
    age_loading = (scaled_base * age_rate).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    extra_members = max(0, req.familyMembersCount - 1)
    family_loading = (scaled_base * Decimal("0.20") * Decimal(extra_members)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    rider_total = Decimal("0.00")
    if req.includeMaternityRider:
        rider_total += Decimal("1800.00")
    if req.includeCriticalIllnessRider:
        rider_total += Decimal("2200.00")
    subtotal = (scaled_base + age_loading + family_loading + rider_total).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    gst = (subtotal * Decimal("0.18")).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    total = (subtotal + gst).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    return {
        "basePremium": str(scaled_base),
        "ageLoading": str(age_loading),
        "familyLoading": str(family_loading),
        "riderTotal": str(rider_total),
        "subtotal": str(subtotal),
        "gstAmount": str(gst),
        "totalAnnualPremium": str(total),
        "currency": "INR",
    }

@router.post("/calculate")
def calculate(req: RatingReq, db: Session = Depends(get_db)):
    plan = db.execute(text("SELECT id, name, base_premium, min_sum_insured, max_sum_insured FROM insurance_plans WHERE id = :id"), {"id": req.planId}).fetchone()
    if not plan:
        raise HTTPException(status_code=404, detail="Plan not found")
    if req.sumInsured < plan.min_sum_insured or req.sumInsured > plan.max_sum_insured:
        raise HTTPException(status_code=400, detail="Sum insured out of plan bounds")
    breakdown = calculate_decimal_premium(Decimal(str(plan.base_premium)), req)
    return {"planId": str(plan.id), "planName": plan.name, "sumInsured": str(req.sumInsured), **breakdown}
