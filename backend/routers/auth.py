"""Register, login, "who am I" and the KYC portal (owner: Harshita; KYC portal by Hemant, 7 Dec).
PS SS-A1 to SS-A5, scenarios 1-3.

KYC portal (simulated, PS SS-A2 and SS-A5), two steps:
  1. Mobile OTP: sandbox code 123456 (like the payment sandbox tokens; no SMS is sent).
  2. Identity check: name as on PAN, date of birth and PAN must match what was registered.
     The stored PAN is decrypted only inside this check; the reply still shows it masked.

PAN: checked, encrypted and masked by backend/pan.py; the clear PAN is never stored or sent back.
Passwords: only an argon2 hash is stored (security.py).
Login errors never say WHICH field was wrong (SS-A3), so nobody can test which emails exist.
"""
import re
from datetime import date

from fastapi import APIRouter, Depends, HTTPException
from fastapi.security import OAuth2PasswordRequestForm
from psycopg.errors import UniqueViolation
from pydantic import BaseModel, EmailStr, Field

from backend.config import DEMO_TODAY
from backend.db import connect
from backend.pan import decrypt_pan, encrypt_pan, mask_pan
from backend.security import create_access_token, get_current_user, hash_password, verify_password

router = APIRouter(prefix="/api/auth", tags=["auth"])

MIN_AGE = 18
LOGIN_ERROR = "Wrong email/mobile or password"   # the same text for every login failure
SANDBOX_OTP = "123456"   # public test value, like "@okbank" for payments (no real SMS gateway)
# One message for any mismatch: it must not tell a stranger which detail (PAN, name, DOB) was right.
KYC_MISMATCH = "These details do not match your registration. Check them against your PAN card."


class RegisterRequest(BaseModel):
    # Pydantic checks the format of each field -> 422 with the field name.
    fullName: str = Field(min_length=2, max_length=100)      # as on PAN
    dob: date
    mobile: str = Field(pattern=r"^[6-9][0-9]{9}$")           # Indian mobile: 10 digits
    email: EmailStr
    pan: str = Field(pattern=r"^[A-Z]{5}[0-9]{4}[A-Z]$")      # 5 letters, 4 digits, 1 letter
    pinCode: str = Field(pattern=r"^[0-9]{6}$")
    password: str = Field(min_length=8, max_length=72)
    consent: bool                                              # terms, privacy and KYC consent


def age_on(dob, day):
    # Full years between dob and day (a birthday later this year does not count yet).
    return day.year - dob.year - ((day.month, day.day) < (dob.month, dob.day))


def is_strong_password(password):
    # At least 8 characters with an upper-case letter, a lower-case letter, a digit and a symbol.
    has_upper = re.search(r"[A-Z]", password) is not None
    has_lower = re.search(r"[a-z]", password) is not None
    has_digit = re.search(r"[0-9]", password) is not None
    has_symbol = re.search(r"[^A-Za-z0-9]", password) is not None
    return len(password) >= 8 and has_upper and has_lower and has_digit and has_symbol


@router.post("/register", status_code=201)
async def register(body: RegisterRequest):
    # Rules Pydantic cannot check alone. 422 = "the input is not acceptable".
    if not is_strong_password(body.password):
        raise HTTPException(422, "Password needs 8+ characters with an upper-case letter, "
                                 "a lower-case letter, a digit and a symbol")
    if age_on(body.dob, DEMO_TODAY) < MIN_AGE:
        raise HTTPException(422, "You must be at least 18 years old to buy a policy")
    if not body.consent:
        raise HTTPException(422, "Please accept the terms, the privacy policy and the KYC consent")

    email = body.email.lower()
    async with await connect() as conn:   # one transaction: user + profile, or nothing
        # Friendly message first (scenario 1: a duplicate email is rejected clearly).
        cur = await conn.execute("SELECT email FROM users WHERE email = %s OR mobile = %s",
                                 (email, body.mobile))
        existing = await cur.fetchone()
        if existing:
            field = "email" if existing["email"] == email else "mobile number"
            raise HTTPException(409, f"An account with this {field} already exists. Please log in.")
        try:
            cur = await conn.execute(
                "INSERT INTO users (email, mobile, password_hash) VALUES (%s, %s, %s) RETURNING id, role",
                (email, body.mobile, hash_password(body.password)),
            )
        except UniqueViolation:
            # Two registrations at the same moment: the UNIQUE column is the real guarantee.
            raise HTTPException(409, "An account with this email or mobile number already exists.")
        user = await cur.fetchone()
        await conn.execute(
            "INSERT INTO customer_profiles (user_id, full_name, dob, pin_code, pan_encrypted,"
            " pan_masked, kyc_status, consent_at) VALUES (%s, %s, %s, %s, %s, %s, 'PENDING', now())",
            (user["id"], body.fullName.strip(), body.dob, body.pinCode,
             encrypt_pan(body.pan), mask_pan(body.pan)),
        )
        await conn.execute(
            "INSERT INTO audit_log (user_id, action, entity, entity_id) VALUES (%s, 'REGISTERED', 'user', %s)",
            (user["id"], user["id"]),
        )
    # Logged in straight away: the page gets a token, like after a login.
    return {"access_token": create_access_token(user), "token_type": "bearer",
            "profile": await load_profile(user["id"])}


# OAuth2PasswordRequestForm reads the form fields "username" and "password". That is the
# standard FastAPI login, so the Authorize button on /docs works too. username = email OR mobile.
@router.post("/login")
async def login(form: OAuth2PasswordRequestForm = Depends()):
    login_name = form.username.strip()
    async with await connect() as conn:
        cur = await conn.execute(
            "SELECT id, role, password_hash FROM users WHERE email = %s OR mobile = %s",
            (login_name.lower(), login_name),
        )
        user = await cur.fetchone()
    if user is None or not verify_password(form.password, user["password_hash"]):
        raise HTTPException(401, LOGIN_ERROR, headers={"WWW-Authenticate": "Bearer"})
    return {"access_token": create_access_token(user), "token_type": "bearer", "role": user["role"]}


@router.get("/me")
async def me(user=Depends(get_current_user)):
    return await load_profile(user["id"])


class OtpRequest(BaseModel):
    otp: str = Field(pattern=r"^[0-9]{6}$")


class KycRequest(BaseModel):
    fullName: str = Field(min_length=2, max_length=100)   # as on PAN
    dob: date
    pan: str = Field(min_length=10, max_length=10)


@router.post("/kyc/otp/send")
async def send_otp(user=Depends(get_current_user)):
    # Step 1a. A real system would text a random code to the mobile; the sandbox uses 123456.
    async with await connect() as conn:
        cur = await conn.execute(
            "SELECT u.mobile FROM users u JOIN customer_profiles p ON p.user_id = u.id WHERE u.id = %s",
            (user["id"],))
        row = await cur.fetchone()
    if row is None:
        raise HTTPException(404, "No customer profile for this account")
    return {"sentTo": row["mobile"][:2] + "******" + row["mobile"][-2:],
            "sandboxNote": "Sandbox: no SMS is sent. Use 123456."}


@router.post("/kyc/otp/verify")
async def verify_otp(body: OtpRequest, user=Depends(get_current_user)):
    # Step 1b (SS-A5): the right code gives the mobile its "verified" badge.
    if body.otp != SANDBOX_OTP:
        raise HTTPException(422, "Wrong OTP. Try again.")
    async with await connect() as conn:
        cur = await conn.execute(
            "UPDATE customer_profiles SET mobile_verified = TRUE WHERE user_id = %s RETURNING user_id",
            (user["id"],))
        if await cur.fetchone() is None:
            raise HTTPException(404, "No customer profile for this account")
    return await load_profile(user["id"])


@router.post("/kyc/verify")
async def verify_kyc(body: KycRequest, user=Depends(get_current_user)):
    # Step 2 (SS-A2): the customer re-enters the details from the PAN card and we compare them
    # with the registration. A real system would also ask the tax department (NSDL) here.
    async with await connect() as conn:
        # FOR UPDATE: two clicks at once are checked one after the other.
        cur = await conn.execute(
            "SELECT full_name, dob, pan_encrypted, mobile_verified, kyc_status FROM customer_profiles"
            " WHERE user_id = %s FOR UPDATE", (user["id"],))
        profile = await cur.fetchone()
        if profile is None:
            raise HTTPException(404, "No customer profile for this account")
        if profile["kyc_status"] == "VERIFIED":
            return await load_profile(user["id"])   # already done: clicking again changes nothing
        if not profile["mobile_verified"]:
            raise HTTPException(409, "Verify your mobile number with the OTP first")

        # Names: ignore upper/lower case and extra spaces ("neha  kulkarni" = "Neha Kulkarni").
        same_name = " ".join(body.fullName.split()).casefold() == " ".join(profile["full_name"].split()).casefold()
        same_pan = body.pan.strip().upper() == decrypt_pan(profile["pan_encrypted"])
        if not (same_name and same_pan and body.dob == profile["dob"]):
            raise HTTPException(422, KYC_MISMATCH)

        await conn.execute("UPDATE customer_profiles SET kyc_status = 'VERIFIED' WHERE user_id = %s", (user["id"],))
        await conn.execute(
            "INSERT INTO audit_log (user_id, action, entity, entity_id, detail)"
            " VALUES (%s, 'KYC_VERIFIED', 'customer', %s, 'mobile OTP + PAN, name and DOB match')",
            (user["id"], user["id"]))
    return await load_profile(user["id"])


async def load_profile(user_id):
    # The only PAN value that ever leaves the server is the masked one.
    async with await connect() as conn:
        cur = await conn.execute(
            "SELECT u.id, u.email, u.mobile, u.role, p.full_name, p.dob, p.pin_code, p.pan_masked,"
            " p.kyc_status, p.mobile_verified FROM users u LEFT JOIN customer_profiles p ON p.user_id = u.id"
            " WHERE u.id = %s",
            (user_id,),
        )
        row = await cur.fetchone()
    return {"id": row["id"], "email": row["email"], "mobile": row["mobile"], "role": row["role"],
            "fullName": row["full_name"], "dob": row["dob"], "pinCode": row["pin_code"],
            "panMasked": row["pan_masked"], "kycStatus": row["kyc_status"],
            "mobileVerified": row["mobile_verified"]}
