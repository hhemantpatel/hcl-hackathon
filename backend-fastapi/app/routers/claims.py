import uuid
from decimal import Decimal
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy import text
from sqlalchemy.orm import Session
from app.core.database import get_db
from app.security import get_current_user

router = APIRouter(prefix="/claims", tags=["Claims"])

class RaiseClaimReq(BaseModel):
    policyId: str
    claimedAmount: Decimal = Field(gt=Decimal("0"))
    description: str

class ClaimDocReq(BaseModel):
    fileName: str
    documentType: str

def _build_tracker(status_val: str, submitted_at) -> list[dict]:
    dt = submitted_at.isoformat() if submitted_at else None
    return [
        {"step": "Intimated", "completed": True, "date": dt},
        {"step": "Documents complete", "completed": status_val in ("DOCUMENTS_COMPLETE", "ELIGIBILITY_CHECK", "APPROVED", "REJECTED"), "date": dt if status_val != "SUBMITTED" else None},
        {"step": "Eligibility check", "completed": status_val in ("ELIGIBILITY_CHECK", "APPROVED", "REJECTED"), "date": None},
        {"step": "Decision", "completed": status_val in ("APPROVED", "REJECTED"), "date": None},
    ]

@router.post("", status_code=status.HTTP_201_CREATED)
def raise_claim(req: RaiseClaimReq, user: dict = Depends(get_current_user), db: Session = Depends(get_db)):
    policy = db.execute(
        text("SELECT id, status FROM policies WHERE id = :pid AND user_id = :uid"),
        {"pid": req.policyId, "uid": user["id"]},
    ).fetchone()
    if not policy:
        raise HTTPException(status_code=404, detail="Policy not found")
    if policy.status != "ACTIVE":
        raise HTTPException(status_code=409, detail="Policy is not active")

    cid = str(uuid.uuid4())
    claim_number = f"CL-{cid[:6].upper()}"
    db.execute(
        text("""
            INSERT INTO claims (id, policy_id, claimed_amount, status, description)
            VALUES (:id, :pid, :amt, 'SUBMITTED', :desc)
        """),
        {"id": cid, "pid": req.policyId, "amt": req.claimedAmount, "desc": req.description.strip()},
    )
    db.commit()
    return {"claimId": cid, "claimNumber": claim_number, "status": "SUBMITTED"}

@router.get("")
def list_my_claims(user: dict = Depends(get_current_user), db: Session = Depends(get_db)):
    rows = db.execute(
        text("""
            SELECT c.id, c.policy_id, c.claimed_amount, c.status, c.description, c.submitted_at
            FROM claims c
            JOIN policies p ON p.id = c.policy_id
            WHERE p.user_id = :uid
            ORDER BY c.submitted_at DESC
        """),
        {"uid": user["id"]},
    ).fetchall()
    return [
        {
            "id": str(r.id),
            "policyId": str(r.policy_id),
            "claimedAmount": str(r.claimed_amount),
            "status": r.status,
            "description": r.description,
            "tracker": _build_tracker(r.status, r.submitted_at),
        }
        for r in rows
    ]

@router.get("/{claim_id}")
def get_claim(claim_id: str, user: dict = Depends(get_current_user), db: Session = Depends(get_db)):
    row = db.execute(
        text("""
            SELECT c.id, c.policy_id, c.claimed_amount, c.status, c.description, c.submitted_at
            FROM claims c
            JOIN policies p ON p.id = c.policy_id
            WHERE c.id = :cid AND p.user_id = :uid
        """),
        {"cid": claim_id, "uid": user["id"]},
    ).fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="Claim not found")

    docs = db.execute(
        text("SELECT document_type, file_name FROM claim_documents WHERE claim_id = :cid"),
        {"cid": claim_id},
    ).fetchall()
    received_types = {d.document_type.upper() for d in docs}
    documents = [
        {"documentType": "DISCHARGE_SUMMARY", "status": "RECEIVED" if "DISCHARGE_SUMMARY" in received_types else "DUE"},
        {"documentType": "HOSPITAL_BILL", "status": "RECEIVED" if "HOSPITAL_BILL" in received_types else "DUE"},
    ]
    return {
        "id": str(row.id),
        "policyId": str(row.policy_id),
        "claimedAmount": str(row.claimed_amount),
        "status": row.status,
        "description": row.description,
        "tracker": _build_tracker(row.status, row.submitted_at),
        "documents": documents,
    }

@router.post("/{claim_id}/documents", status_code=status.HTTP_201_CREATED)
def upload_document(claim_id: str, req: ClaimDocReq, user: dict = Depends(get_current_user), db: Session = Depends(get_db)):
    owner = db.execute(
        text("""
            SELECT c.id FROM claims c
            JOIN policies p ON p.id = c.policy_id
            WHERE c.id = :cid AND p.user_id = :uid
        """),
        {"cid": claim_id, "uid": user["id"]},
    ).fetchone()
    if not owner:
        raise HTTPException(status_code=404, detail="Claim not found")

    did = str(uuid.uuid4())
    doc_type = req.documentType.strip().upper()
    db.execute(
        text("""
            INSERT INTO claim_documents (id, claim_id, file_name, document_type, storage_key)
            VALUES (:id, :cid, :fn, :dt, :sk)
        """),
        {"id": did, "cid": claim_id, "fn": req.fileName.strip(), "dt": doc_type, "sk": f"synthetic/{claim_id}/{req.fileName.strip()}"},
    )
    db.commit()
    return {"documentId": did, "documentType": doc_type, "status": "RECEIVED"}
