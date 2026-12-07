import re
import uuid
from datetime import date, datetime, timezone
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, field_validator
from sqlalchemy import text
from sqlalchemy.orm import Session
from app.core.database import get_db
from app.pan import encrypt_pan, mask_pan, validate_pan
from app.security import create_access_token, get_current_user, hash_password, verify_password

router = APIRouter(prefix="/auth", tags=["Auth & KYC"])

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
PIN_RE = re.compile(r"^\d{6}$")
MOBILE_RE = re.compile(r"^\d{10}$")

class RegisterReq(BaseModel):
    fullName: str
    email: str
    mobile: str
    password: str
    pan: str
    dob: date
    pinCode: str
    consent: bool

    @field_validator("email")
    @classmethod
    def check_email(cls, v: str) -> str:
        cleaned = v.strip().lower()
        if not EMAIL_RE.match(cleaned):
            raise ValueError("Invalid email format")
        return cleaned

    @field_validator("mobile")
    @classmethod
    def check_mobile(cls, v: str) -> str:
        cleaned = v.strip()
        if not MOBILE_RE.match(cleaned):
            raise ValueError("Mobile must be 10 digits")
        return cleaned

    @field_validator("password")
    @classmethod
    def check_password(cls, v: str) -> str:
        if len(v) < 8 or not any(c.isdigit() for c in v) or not any(c.isalpha() for c in v):
            raise ValueError("Password must be at least 8 chars with letters and digits")
        return v

    @field_validator("pan")
    @classmethod
    def check_pan(cls, v: str) -> str:
        return validate_pan(v)

    @field_validator("pinCode")
    @classmethod
    def check_pin(cls, v: str) -> str:
        if not PIN_RE.match(v.strip()):
            raise ValueError("PIN code must be 6 digits")
        return v.strip()

    @field_validator("dob")
    @classmethod
    def check_age(cls, v: date) -> date:
        today = date.today()
        age = today.year - v.year - ((today.month, today.day) < (v.month, v.day))
        if age < 18:
            raise ValueError("Applicant must be at least 18 years old")
        return v

    @field_validator("consent")
    @classmethod
    def check_consent(cls, v: bool) -> bool:
        if not v:
            raise ValueError("Consent is required")
        return v

class LoginReq(BaseModel):
    identifier: str  # email or mobile
    password: str

@router.post("/register", status_code=status.HTTP_201_CREATED)
def register(req: RegisterReq, db: Session = Depends(get_db)):
    dup = db.execute(
        text("SELECT id FROM users WHERE email = :e OR mobile = :m"),
        {"e": req.email, "m": req.mobile},
    ).fetchone()
    if dup:
        raise HTTPException(status_code=409, detail="Email or mobile already exists")

    uid = str(uuid.uuid4())
    pan_masked = mask_pan(req.pan)
    pan_enc = encrypt_pan(req.pan)

    db.execute(
        text("""
            INSERT INTO users (id, email, mobile, password_hash, full_name, role, kyc_verified)
            VALUES (:id, :e, :m, :p, :n, 'CUSTOMER', true)
        """),
        {"id": uid, "e": req.email, "m": req.mobile, "p": hash_password(req.password), "n": req.fullName.strip()},
    )
    db.execute(
        text("""
            INSERT INTO customer_profiles (id, user_id, pan_encrypted, pan_masked, dob, pin_code, kyc_status, consent_at)
            VALUES (:pid, :uid, :pe, :pm, :dob, :pin, 'VERIFIED', :ca)
        """),
        {
            "pid": str(uuid.uuid4()),
            "uid": uid,
            "pe": pan_enc,
            "pm": pan_masked,
            "dob": req.dob,
            "pin": req.pinCode,
            "ca": datetime.now(timezone.utc),
        },
    )
    db.commit()

    token = create_access_token(uid, req.email, "CUSTOMER")
    return {
        "token": token,
        "userId": uid,
        "email": req.email,
        "fullName": req.fullName.strip(),
        "role": "CUSTOMER",
        "panMasked": pan_masked,
        "kycStatus": "VERIFIED",
    }

@router.post("/login")
def login(req: LoginReq, db: Session = Depends(get_db)):
    ident = req.identifier.strip().lower()
    row = db.execute(
        text("SELECT id, email, password_hash, full_name, role, kyc_verified FROM users WHERE email = :i OR mobile = :i"),
        {"i": ident},
    ).fetchone()
    if not row or not verify_password(req.password, row.password_hash):
        raise HTTPException(status_code=401, detail="Invalid email/mobile or password")

    token = create_access_token(str(row.id), row.email, row.role)
    return {
        "token": token,
        "userId": str(row.id),
        "email": row.email,
        "fullName": row.full_name,
        "role": row.role,
        "kycVerified": row.kyc_verified,
    }

@router.get("/me")
def me(user: dict = Depends(get_current_user), db: Session = Depends(get_db)):
    row = db.execute(
        text("""
            SELECT u.id, u.full_name, u.email, u.role, cp.pan_masked, cp.kyc_status, cp.dob
            FROM users u
            LEFT JOIN customer_profiles cp ON cp.user_id = u.id
            WHERE u.id = :uid
        """),
        {"uid": user["id"]},
    ).fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="User not found")

    age: Optional[int] = None
    if row.dob:
        today = date.today()
        age = today.year - row.dob.year - ((today.month, today.day) < (row.dob.month, row.dob.day))

    return {
        "userId": str(row.id),
        "name": row.full_name,
        "email": row.email,
        "role": row.role,
        "panMasked": row.pan_masked,
        "kycStatus": row.kyc_status or "PENDING",
        "age": age,
    }
