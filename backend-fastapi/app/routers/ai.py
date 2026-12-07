from decimal import Decimal
from typing import Optional
from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy import text
from sqlalchemy.orm import Session
from app.core.database import get_db
from app.routers.rating import RatingReq, calculate_decimal_premium

router = APIRouter(prefix="/ai", tags=["AI Modules"])

class AdvisorReq(BaseModel):
    query: str
    applicantAge: Optional[int] = 32
    familyMembersCount: Optional[int] = 1
    desiredSumInsured: Optional[Decimal] = Decimal("500000.00")

class RagReq(BaseModel):
    question: str
    wordingVersion: Optional[str] = "v1.0"

@router.post("/advisor/recommend")
def recommend(req: AdvisorReq, db: Session = Depends(get_db)):
    plans = db.execute(text("SELECT id, code, name, tier, base_premium, min_sum_insured, max_sum_insured FROM insurance_plans WHERE active = true ORDER BY base_premium ASC")).fetchall()
    recs = []
    for p in plans:
        bounded = max(Decimal(str(p.min_sum_insured)), min(Decimal(str(p.max_sum_insured)), req.desiredSumInsured or Decimal("500000.00")))
        calc = calculate_decimal_premium(Decimal(str(p.base_premium)), RatingReq(planId=str(p.id), sumInsured=bounded, primaryApplicantAge=req.applicantAge or 32, familyMembersCount=req.familyMembersCount or 1))
        recs.append({"planId": str(p.id), "planCode": p.code, "planName": p.name, "tier": p.tier, "sumInsured": str(bounded), "totalAnnualPremium": calc["totalAnnualPremium"]})
    return {"extractedNeeds": req.query, "recommendations": recs}

@router.post("/rag/ask")
def ask_rag(req: RagReq, db: Session = Depends(get_db)):
    version = (req.wordingVersion or "v1.0").strip()
    rows = db.execute(text("SELECT version, content FROM plan_wordings WHERE version = :v"), {"v": version}).fetchall()
    if not rows:
        return {"answer": f"No approved policy wordings found for {version}.", "wordingVersion": version, "grounded": False, "citations": []}
    return {"answer": f"Based on policy wording {version}: {rows[0].content}", "wordingVersion": version, "grounded": True, "citations": [{"version": r.version, "excerpt": r.content} for r in rows]}
