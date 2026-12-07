import uuid
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, EmailStr
from sqlalchemy import text
from sqlalchemy.orm import Session
from app.core.database import get_db
from app.core.security import hash_password, verify_password, create_access_token, get_current_user_id

router = APIRouter(tags=["Auth & KYC"])

class RegisterReq(BaseModel):
    email: EmailStr
    password: str
    fullName: str

class LoginReq(BaseModel):
    email: EmailStr
    password: str

class KycReq(BaseModel):
    documentType: str
    documentNumber: str

@router.post("/auth/register", status_code=status.HTTP_201_CREATED)
def register(req: RegisterReq, db: Session = Depends(get_db)):
    email = req.email.strip().lower()
    existing = db.execute(text("SELECT id FROM users WHERE email = :e"), {"e": email}).fetchone()
    if existing:
        raise HTTPException(status_code=409, detail="Email is already registered")
    uid = str(uuid.uuid4())
    db.execute(
        text("INSERT INTO users (id, email, password_hash, full_name, role, kyc_verified) VALUES (:id, :e, :p, :n, 'CUSTOMER', false)"),
        {"id": uid, "e": email, "p": hash_password(req.password), "n": req.fullName.strip()},
    )
    db.commit()
    token = create_access_token(uid, email, "CUSTOMER")
    return {"token": token, "userId": uid, "email": email, "fullName": req.fullName.strip(), "role": "CUSTOMER", "kycVerified": False}

@router.post("/auth/login")
def login(req: LoginReq, db: Session = Depends(get_db)):
    email = req.email.strip().lower()
    row = db.execute(text("SELECT id, password_hash, full_name, role, kyc_verified FROM users WHERE email = :e"), {"e": email}).fetchone()
    if not row or not verify_password(req.password, row.password_hash):
        raise HTTPException(status_code=401, detail="Invalid credentials")
    token = create_access_token(str(row.id), email, row.role)
    return {"token": token, "userId": str(row.id), "email": email, "fullName": row.full_name, "role": row.role, "kycVerified": row.kyc_verified}

@router.post("/kyc/verify")
def verify_kyc(req: KycReq, user_id: str = Depends(get_current_user_id), db: Session = Depends(get_db)):
    raw = req.documentNumber.strip()
    masked = "****" if len(raw) <= 4 else ("*" * (len(raw) - 4) + raw[-4:])
    kid = str(uuid.uuid4())
    db.execute(
        text("INSERT INTO kyc_records (id, user_id, document_type, document_number_masked, status) VALUES (:id, :uid, :dt, :dm, 'VERIFIED')"),
        {"id": kid, "uid": user_id, "dt": req.documentType.strip().upper(), "dm": masked},
    )
    db.execute(text("UPDATE users SET kyc_verified = true WHERE id = :uid"), {"uid": user_id})
    db.commit()
    return {"kycId": kid, "userId": user_id, "documentType": req.documentType.upper(), "documentNumberMasked": masked, "status": "VERIFIED"}
